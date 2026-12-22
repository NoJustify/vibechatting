"""Буфер обміну та натискання Cmd+A / C / V у macOS. Ті самі функції, що й keys.py.

Потрібен дозвіл «Доступність» (Системні параметри → Приватність і безпека).
"""
import ctypes
import ctypes.util
import subprocess
import time
import uuid

quartz = ctypes.CDLL(ctypes.util.find_library("ApplicationServices"))
quartz.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
quartz.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
quartz.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
quartz.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
quartz.CGEventSourceFlagsState.restype = ctypes.c_uint64
quartz.CGEventSourceFlagsState.argtypes = [ctypes.c_int32]
quartz.AXIsProcessTrusted.restype = ctypes.c_bool
foundation = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
foundation.CFRelease.argtypes = [ctypes.c_void_p]

# Віртуальні коди клавіш і прапорці модифікаторів.
A, C, V = 0, 8, 9
SHIFT, CONTROL, OPTION, COMMAND = 0x20000, 0x40000, 0x80000, 0x100000
RELEASE_DELAY = 0.2
UTF8 = {"LANG": "en_US.UTF-8", "LC_CTYPE": "en_US.UTF-8"}  # без цього pbcopy псує кирилицю


def wait_for_release(timeout=3.0):
    """Поки ви тримаєте Option, наш Cmd+C перетворився б на іншу комбінацію."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not quartz.CGEventSourceFlagsState(0) & (SHIFT | CONTROL | OPTION | COMMAND):
            return
        time.sleep(0.02)


class Keyboard:
    def __init__(self, token_file=None):
        if not quartz.AXIsProcessTrusted():
            raise RuntimeError("надайте дозвіл «Доступність» для VibeChatting")

    def ctrl(self, code):
        """У macOS роль Ctrl у копіюванні та вставці виконує Cmd."""
        for pressed in (True, False):
            event = quartz.CGEventCreateKeyboardEvent(None, code, pressed)
            quartz.CGEventSetFlags(event, COMMAND)
            quartz.CGEventPost(0, event)
            foundation.CFRelease(event)
        time.sleep(0.15)


def clipboard_get():
    result = subprocess.run(["pbpaste"], capture_output=True, env=UTF8, timeout=3)
    return result.stdout.decode(errors="replace") or None


def clipboard_set(text, sensitive=False):
    subprocess.run(["pbcopy"], input=(text or "").encode(), env=UTF8, timeout=3)


def _objc():
    objc = ctypes.CDLL(ctypes.util.find_library("objc"))
    ctypes.CDLL(ctypes.util.find_library("AppKit"))  # без нього немає класу NSPasteboard
    for function in (objc.objc_getClass, objc.sel_registerName):
        function.restype, function.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
    return objc


def _send(receiver, selector, *args, types=(), result=ctypes.c_void_p):
    """[receiver selector:args] — кожному виклику потрібні свої точні типи."""
    objc = _objc()
    send = ctypes.cast(objc.objc_msgSend, ctypes.CFUNCTYPE(result, ctypes.c_void_p, ctypes.c_void_p, *types))
    return send(receiver, objc.sel_registerName(selector), *args)


def _class(name):
    return _objc().objc_getClass(name)


def _items(array):
    count = _send(array, b"count", result=ctypes.c_size_t) if array else 0
    return [_send(array, b"objectAtIndex:", i, types=[ctypes.c_size_t]) for i in range(count)]


def clipboard_save():
    """[[(тип, байти)]] — по списку на кожен елемент буфера, або None, якщо він порожній."""
    pasteboard = _send(_class(b"NSPasteboard"), b"generalPasteboard")
    saved = []
    for item in _items(_send(pasteboard, b"pasteboardItems")):
        formats = []
        for kind in _items(_send(item, b"types")):
            data = _send(item, b"dataForType:", kind, types=[ctypes.c_void_p])
            if data:
                size = _send(data, b"length", result=ctypes.c_size_t)
                name = _send(kind, b"UTF8String", result=ctypes.c_char_p)
                formats.append((name, ctypes.string_at(_send(data, b"bytes"), size) if size else b""))
        if formats:
            saved.append(formats)
    return saved or None


def clipboard_restore(saved):
    pasteboard = _send(_class(b"NSPasteboard"), b"generalPasteboard")
    _send(pasteboard, b"clearContents", result=ctypes.c_long)
    items = _send(_class(b"NSMutableArray"), b"array")
    for formats in saved or []:
        item = _send(_send(_class(b"NSPasteboardItem"), b"alloc"), b"init")
        for name, data in formats:
            kind = _send(_class(b"NSString"), b"stringWithUTF8String:", name, types=[ctypes.c_char_p])
            value = _send(_class(b"NSData"), b"dataWithBytes:length:", data, len(data),
                          types=[ctypes.c_char_p, ctypes.c_size_t])
            _send(item, b"setData:forType:", value, kind, types=[ctypes.c_void_p] * 2, result=ctypes.c_bool)
        _send(items, b"addObject:", item, types=[ctypes.c_void_p], result=None)
    if saved:
        _send(pasteboard, b"writeObjects:", items, types=[ctypes.c_void_p], result=ctypes.c_bool)


def _copy(keyboard, select_all_if_empty, delay):
    time.sleep(delay)
    wait_for_release()
    before = clipboard_save()
    marker = "vibechatting-" + uuid.uuid4().hex
    clipboard_set(marker)

    def copied():
        keyboard.ctrl(C)
        text = clipboard_get()
        return "" if text in (None, marker) else text.strip()

    try:
        text, whole = copied(), False
        if not text and select_all_if_empty:
            keyboard.ctrl(A)
            text, whole = copied(), True
    finally:
        clipboard_restore(before)
    return text, whole


def grab(keyboard, delay=RELEASE_DELAY):
    return _copy(keyboard, True, delay)


def copy_selection(keyboard, delay=RELEASE_DELAY):
    return _copy(keyboard, False, delay)[0]


def _hide_app():
    """[NSApp hide:nil] — фокус повертається у вікно, з якого нас викликали."""
    objc = ctypes.CDLL(ctypes.util.find_library("objc"))
    objc.objc_getClass.restype = objc.sel_registerName.restype = ctypes.c_void_p
    send = ctypes.cast(objc.objc_msgSend, ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                                           ctypes.c_void_p))
    app = send(objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication"), None)
    send(app, objc.sel_registerName(b"hide:"), None)


def paste(keyboard, whole):
    _hide_app()
    time.sleep(0.4)
    wait_for_release()
    if whole:
        keyboard.ctrl(A)
    keyboard.ctrl(V)
