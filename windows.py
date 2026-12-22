"""Усе інше, що залежить від Windows: клавіші, мікрофон, знімок вікна, сповіщення. Пара до linux.py."""
import ctypes
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

import config
from i18n import tr

__all__ = ["setup", "notify", "screenshot", "microphones", "record_command", "stop_recording", "read_selection",
           "key_code", "hotkey_owner", "apply_hotkeys", "start_hotkeys"]

# Інакше дочірні процеси пишуть українською в кодуванні системи.
os.environ["PYTHONUTF8"] = "1"

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetAsyncKeyState.restype = ctypes.c_short

MODIFIERS = {"Alt": 1, "Ctrl": 2, "Shift": 4, "Meta": 8}
KEYS = {"Space": 0x20, "PgUp": 0x21, "PgDown": 0x22, "End": 0x23, "Home": 0x24, "Left": 0x25, "Up": 0x26,
        "Right": 0x27, "Down": 0x28, "Ins": 0x2D, "Del": 0x2E, "Pause": 0x13,
        **{chr(c): c for c in range(ord("A"), ord("Z") + 1)}, **{str(d): 0x30 + d for d in range(10)},
        **{f"F{n}": 0x6F + n for n in range(1, 25)}}
NOREPEAT, WM_HOTKEY, PM_REMOVE = 0x4000, 0x0312, 1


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
    """Windows не каже, хто тримає клавішу: лише пробуємо зареєструвати."""
    if shortcut in config.load()["hotkeys"].values():
        return ""  # це наші власні, їх уже тримає значок у треї
    modifiers, key = parse(shortcut)
    if not user32.RegisterHotKey(None, 0xB000, modifiers, key):
        return tr("іншою програмою або Windows")
    user32.UnregisterHotKey(None, 0xB000)
    return ""


def setup():
    pass  # ярлики створює інсталятор, клавіші тримає значок у треї


def apply_hotkeys(hotkeys):
    pass  # listen_hotkeys сам помічає зміну settings.json


def listen_hotkeys(on_error):
    """Нескінченний цикл для окремого потоку: реєструє клавіші й запускає vibechatting.py."""
    modes = list(config.HOTKEY_NAMES)
    script = str(Path(__file__).with_name("vibechatting.py"))
    stamp, held, child, held_key = object(), False, None, 0
    message = wintypes.MSG()
    while True:
        current = config.SETTINGS.stat().st_mtime if config.SETTINGS.exists() else 0
        if current != stamp:
            stamp, hotkeys = current, config.load()["hotkeys"]
            for number, mode in enumerate(modes):
                user32.UnregisterHotKey(None, number)
                parsed = parse(hotkeys[mode])
                if not parsed or not user32.RegisterHotKey(None, number, parsed[0] | NOREPEAT, parsed[1]):
                    on_error(tr("Клавіша {} зайнята. Виберіть іншу в налаштуваннях.").format(hotkeys[mode]))
        while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, PM_REMOVE):
            if message.message != WM_HOTKEY:
                continue
            mode = modes[message.wParam]
            user32.AllowSetForegroundWindow(-1)  # щоб нове вікно вийшло наперед
            if mode != "dictate":
                subprocess.Popen([sys.executable, script, mode])
            elif child is None or child.poll() is not None:
                child = subprocess.Popen([sys.executable, script, mode], stdin=subprocess.PIPE)
                held, held_key = True, message.lParam >> 16 & 0xFFFF
        if held and not user32.GetAsyncKeyState(held_key) & 0x8000:
            held = False
            child.stdin.close()
        time.sleep(0.02)


def start_hotkeys(app, on_error):
    """Клавіші слухає окремий потік; помилки показує головний: значком з іншого потоку користуватися не можна."""
    from PyQt6.QtCore import QTimer
    errors = []
    threading.Thread(target=listen_hotkeys, args=(errors.append,), daemon=True).start()
    timer = QTimer(app, interval=500)
    timer.timeout.connect(lambda: errors and on_error(errors.pop(0)))
    timer.start()


def notify(title, text):
    user32.MessageBoxW(None, text, title, 0x40 | 0x10000)  # значок «інформація», поверх вікон


def screenshot():
    """Знімок активного вікна. Потрібен уже створений QApplication."""
    from PyQt6.QtCore import QBuffer, QIODevice
    from PyQt6.QtGui import QGuiApplication
    window = user32.GetForegroundWindow()
    image = QGuiApplication.primaryScreen().grabWindow(window or 0)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    return bytes(buffer.data()) if not image.isNull() and image.save(buffer, "PNG") else None


def read_selection():
    return ""  # у Windows немає primary selection; виділене бере Ctrl+C


def microphones():
    """[(ід, назва)]. Опитуємо в окремому процесі: sounddevice стоїть у venv."""
    code = ("import sounddevice as s\n"
            "for d in s.query_devices():\n"
            "    if d['max_input_channels'] and d['hostapi'] == s.default.hostapi: print(d['name'])")
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, encoding="utf-8",
                            errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
    return [(name, name) for name in result.stdout.splitlines()]


def record_command(path, microphone=""):
    return sys.executable, [str(Path(__file__).with_name("record.py")), path, microphone]


def stop_recording(process):
    process.closeWriteChannel()  # record.py дописує WAV і виходить
