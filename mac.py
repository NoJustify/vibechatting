"""Усе інше, що залежить від macOS: клавіші, знімок вікна, мікрофон, сповіщення. Пара до linux.py.

У клавішах «Ctrl» означає Command, «Meta» — Control, «Alt» — Option (так їх називає Qt).
"""
import ctypes
import ctypes.util
import subprocess
import sys
import tempfile
from pathlib import Path

import config
from i18n import tr

__all__ = ["setup", "notify", "screenshot", "microphones", "record_command", "stop_recording", "read_selection",
           "key_code", "hotkey_owner", "apply_hotkeys", "start_hotkeys"]

MODIFIERS = {"Ctrl": 0x0100, "Shift": 0x0200, "Alt": 0x0800, "Meta": 0x1000}
LETTERS = dict(zip("ASDFHGZXCVBQWERYT123465", (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18,
                                              19, 20, 21, 22, 23)))
KEYS = {**LETTERS, "9": 25, "7": 26, "8": 28, "0": 29, "O": 31, "U": 32, "I": 34, "P": 35, "L": 37, "J": 38,
        "K": 40, "N": 45, "M": 46, "Space": 49, "Home": 115, "PgUp": 116, "Del": 117, "End": 119, "PgDown": 121,
        "Left": 123, "Right": 124, "Down": 125, "Up": 126,
        "F1": 122, "F2": 120, "F3": 99, "F4": 118, "F5": 96, "F6": 97, "F7": 98, "F8": 100, "F9": 101,
        "F10": 109, "F11": 103, "F12": 111}
KEYBOARD_CLASS, PRESSED, RELEASED = 0x6B657962, 5, 6  # 'keyb'


class EventType(ctypes.Structure):
    _fields_ = [("event_class", ctypes.c_uint32), ("kind", ctypes.c_uint32)]


class HotKeyID(ctypes.Structure):
    _fields_ = [("signature", ctypes.c_uint32), ("id", ctypes.c_uint32)]


HANDLER = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)


def _carbon():
    carbon = ctypes.CDLL(ctypes.util.find_library("Carbon"))
    carbon.GetApplicationEventTarget.restype = ctypes.c_void_p
    carbon.InstallEventHandler.argtypes = [ctypes.c_void_p, HANDLER, ctypes.c_ulong, ctypes.POINTER(EventType),
                                           ctypes.c_void_p, ctypes.c_void_p]
    carbon.RegisterEventHotKey.argtypes = [ctypes.c_uint32, ctypes.c_uint32, HotKeyID, ctypes.c_void_p,
                                           ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    carbon.UnregisterEventHotKey.argtypes = [ctypes.c_void_p]
    carbon.GetEventKind.argtypes = [ctypes.c_void_p]
    carbon.GetEventKind.restype = ctypes.c_uint32
    carbon.GetEventParameter.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                         ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
    return carbon


def parse(shortcut):
    """'Ctrl+Alt+PgUp' → (модифікатори, код клавіші) або None."""
    *modifiers, key = shortcut.split("+")
    if key not in KEYS or any(m not in MODIFIERS for m in modifiers):
        return None
    return sum(MODIFIERS[m] for m in set(modifiers)), KEYS[key]


def key_code(shortcut):
    parsed = parse(shortcut)
    return (parsed[0] << 8 | parsed[1]) if parsed else 0


def hotkey_owner(shortcut):
    return ""  # macOS не повідомляє, хто тримає клавішу; перевірте вручну, чи вона спрацьовує


def setup():
    pass


def apply_hotkeys(hotkeys):
    pass  # start_hotkeys сам помічає зміну settings.json


def start_hotkeys(app, on_error):
    """Реєструє клавіші в головному потоці: події приносить цикл Qt. Дозволів не потребує."""
    from PyQt6.QtCore import QTimer
    carbon = _carbon()
    target = carbon.GetApplicationEventTarget()
    modes = list(config.HOTKEY_NAMES)
    script = str(Path(__file__).with_name("vibechatting.py"))
    state = {"stamp": None, "refs": [], "child": None}

    def handle(_next, event, _data):
        key = HotKeyID()
        carbon.GetEventParameter(event, 0x2D2D2D2D, 0x686B6964, None, ctypes.sizeof(key), None,  # '----', 'hkid'
                                 ctypes.byref(key))
        mode, down = modes[key.id], carbon.GetEventKind(event) == PRESSED
        child = state["child"]
        if mode != "dictate":
            if down:
                subprocess.Popen([sys.executable, script, mode])
        elif down and (child is None or child.poll() is not None):
            state["child"] = subprocess.Popen([sys.executable, script, mode], stdin=subprocess.PIPE)
        elif not down and child and not child.stdin.closed:
            child.stdin.close()
        return 0

    handler = HANDLER(handle)
    kinds = (EventType * 2)(EventType(KEYBOARD_CLASS, PRESSED), EventType(KEYBOARD_CLASS, RELEASED))
    carbon.InstallEventHandler(target, handler, 2, kinds, None, None)

    def reload():
        stamp = config.SETTINGS.stat().st_mtime if config.SETTINGS.exists() else 0
        if stamp == state["stamp"]:
            return
        state["stamp"] = stamp
        for ref in state["refs"]:
            carbon.UnregisterEventHotKey(ref)
        state["refs"] = []
        hotkeys = config.load()["hotkeys"]
        for number, mode in enumerate(modes):
            parsed, ref = parse(hotkeys[mode]), ctypes.c_void_p()
            if not parsed or carbon.RegisterEventHotKey(parsed[1], parsed[0], HotKeyID(0x76696265, number),
                                                        target, 0, ctypes.byref(ref)):
                on_error(tr("Клавіша {} зайнята. Виберіть іншу в налаштуваннях.").format(hotkeys[mode]))
            else:
                state["refs"].append(ref)

    reload()
    timer = QTimer(app, interval=1000)
    timer.timeout.connect(reload)
    timer.start()
    app.hotkeys = (carbon, handler, state)  # інакше збирач сміття прибере обробник


def notify(title, text):
    subprocess.run(["osascript", "-e", "on run {t, m}", "-e", "display notification m with title t", "-e", "end run",
                    title, text])


def screenshot():
    """Знімок головного екрана (потрібен дозвіл «Запис екрана»). Файл одразу видаляється."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "chat.png"
        subprocess.run(["screencapture", "-x", "-m", str(path)], capture_output=True, timeout=10)
        return path.read_bytes() if path.exists() else None


def read_selection():
    return ""


def microphones():
    """[(ід, назва)]. Опитуємо окремим процесом, як і у Windows."""
    code = ("import sounddevice as s\n"
            "for d in s.query_devices():\n"
            "    if d['max_input_channels']: print(d['name'])")
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, errors="replace")
    return [(name, name) for name in result.stdout.splitlines()]


def record_command(path, microphone=""):
    return sys.executable, [str(Path(__file__).with_name("record.py")), path, microphone]


def stop_recording(process):
    process.closeWriteChannel()
