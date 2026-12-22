"""Буфер обміну та натискання Ctrl+A / C / V у Windows (лише ctypes). Ті самі функції, що й keys.py."""
import ctypes
import time
import uuid
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# Без явних типів 64-бітні вказівники обрізаються.
for function, result, arguments in (
        (user32.OpenClipboard, wintypes.BOOL, [wintypes.HWND]),
        (user32.CloseClipboard, wintypes.BOOL, []),
        (user32.EmptyClipboard, wintypes.BOOL, []),
        (user32.GetClipboardData, wintypes.HANDLE, [wintypes.UINT]),
        (user32.SetClipboardData, wintypes.HANDLE, [wintypes.UINT, wintypes.HANDLE]),
        (user32.RegisterClipboardFormatW, wintypes.UINT, [wintypes.LPCWSTR]),
        (user32.GetForegroundWindow, wintypes.HWND, []),
        (user32.SetForegroundWindow, wintypes.BOOL, [wintypes.HWND]),
        (user32.GetAsyncKeyState, ctypes.c_short, [ctypes.c_int]),
        (kernel32.GlobalAlloc, wintypes.HGLOBAL, [wintypes.UINT, ctypes.c_size_t]),
        (kernel32.GlobalLock, ctypes.c_void_p, [wintypes.HGLOBAL]),
        (kernel32.GlobalUnlock, wintypes.BOOL, [wintypes.HGLOBAL]),
        (kernel32.GlobalSize, ctypes.c_size_t, [wintypes.HGLOBAL]),
        (user32.EnumClipboardFormats, wintypes.UINT, [wintypes.UINT])):
    function.restype, function.argtypes = result, arguments

CF_UNICODETEXT, GMEM_MOVEABLE, KEYUP = 13, 2, 2
CTRL, SHIFT, ALT, LWIN, RWIN = 0x11, 0x10, 0x12, 0x5B, 0x5C
A, C, V = 0x41, 0x43, 0x56
RELEASE_DELAY = 0.2
# Не копіюються як пам'ять: дескриптори GDI (Windows відтворить їх з інших форматів) і службові дані OLE.
NOT_SAVED = {2, 3, 9, 14, 0x80, 0x82, 0x83, 0x8E,
             *(user32.RegisterClipboardFormatW(name) for name in ("DataObject", "Ole Private Data"))}
# Вікно, з якого нас викликали: запам'ятовуємо до появи власного.
TARGET = user32.GetForegroundWindow()


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class MOUSEINPUT(ctypes.Structure):  # найбільший варіант об'єднання: задає розмір INPUT
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _UNION)]


def wait_for_release(timeout=3.0):
    """Поки ви тримаєте Alt чи Win, наш Ctrl+C перетворився б на іншу комбінацію."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not any(user32.GetAsyncKeyState(key) & 0x8000 for key in (CTRL, SHIFT, ALT, LWIN, RWIN)):
            return
        time.sleep(0.02)


class Keyboard:
    def __init__(self, token_file=None):
        pass  # дозволів Windows не питає

    def ctrl(self, code):
        events = (INPUT * 4)(*(INPUT(type=1, ki=KEYBDINPUT(wVk=key, dwFlags=flags))
                               for key, flags in ((CTRL, 0), (code, 0), (code, KEYUP), (CTRL, KEYUP))))
        if user32.SendInput(4, events, ctypes.sizeof(INPUT)) != 4:
            raise OSError("Windows не прийняла натискання (вікно запущене від адміністратора?)")
        time.sleep(0.15)


def _open():
    for _ in range(50):  # буфер може на мить тримати інша програма
        if user32.OpenClipboard(None):
            return
        time.sleep(0.02)
    raise OSError("буфер обміну зайнятий")


def clipboard_get():
    _open()
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        pointer = kernel32.GlobalLock(handle)
        try:
            return ctypes.wstring_at(pointer).replace("\r\n", "\n")
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def _put(kind, data):
    handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    pointer = kernel32.GlobalLock(handle)
    ctypes.memmove(pointer, data, len(data))
    kernel32.GlobalUnlock(handle)
    user32.SetClipboardData(kind, handle)


def clipboard_set(text, sensitive=False):
    _open()
    try:
        user32.EmptyClipboard()
        if text is None:
            return
        _put(CF_UNICODETEXT, text.replace("\n", "\r\n").encode("utf-16-le") + b"\0\0")
        if sensitive:  # не зберігати в історії буфера (Win+V)
            _put(user32.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing"), b"\0")
    finally:
        user32.CloseClipboard()


def clipboard_save():
    """[(формат, байти)] усього, що є в буфері, або None, якщо він порожній чи зайнятий."""
    try:
        _open()
    except OSError:
        return None
    try:
        saved, kind = [], 0
        while kind := user32.EnumClipboardFormats(kind):
            if kind in NOT_SAVED or 0x200 <= kind < 0x400:  # приватні формати програм
                continue
            handle = user32.GetClipboardData(kind)
            size = kernel32.GlobalSize(handle) if handle else 0
            pointer = kernel32.GlobalLock(handle) if size else None
            if pointer:
                saved.append((kind, ctypes.string_at(pointer, size)))
                kernel32.GlobalUnlock(handle)
        return saved or None
    finally:
        user32.CloseClipboard()


def clipboard_restore(saved):
    _open()
    try:
        user32.EmptyClipboard()
        for kind, data in saved or []:
            _put(kind, data)
    finally:
        user32.CloseClipboard()


def _copy(keyboard, select_all_if_empty, delay):
    time.sleep(delay)
    wait_for_release()
    before = clipboard_save()
    marker = "vibechatting-" + uuid.uuid4().hex
    clipboard_set(marker, sensitive=True)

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


def paste(keyboard, whole):
    user32.SetForegroundWindow(TARGET)
    time.sleep(0.4)
    wait_for_release()
    if whole:
        keyboard.ctrl(A)
    keyboard.ctrl(V)
