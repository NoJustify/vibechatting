#!/usr/bin/env python3
"""Усе, що залежить від Linux (KDE та GNOME): клавіші, мікрофон, знімок вікна, сповіщення.

Для іншої системи потрібен модуль з тими самими функціями (і свій keys.py).
`linux.py apply` призначає клавіші з налаштувань.
"""
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse

import config
from i18n import tr

SERVICE_UNIT = "vibechatting-hotkey.service"
# У KDE є власні засоби; решта середовищ іде через портали.
KDE = "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")


def notify(title, text):
    subprocess.run(["notify-send", title, text])


def screenshot():
    """Знімок активного вікна (поза KDE — всього екрана). Файл одразу видаляється."""
    if not KDE:
        return _portal_screenshot()
    with tempfile.TemporaryDirectory(dir=os.environ.get("XDG_RUNTIME_DIR")) as tmp:
        path = Path(tmp) / "chat.png"
        try:
            subprocess.run(["spectacle", "-b", "-n", "-a", "-o", str(path)], capture_output=True, timeout=10)
            return path.read_bytes()
        except (OSError, subprocess.TimeoutExpired):
            return None


def _portal_screenshot():
    try:
        import portal
        path = Path(unquote(urlparse(portal.screenshot_uri()).path))
        data = path.read_bytes()
        path.unlink(missing_ok=True)  # портал щойно створив його для нас
        return data
    except Exception as e:
        print(f"vibechatting: знімок екрана недоступний: {e}", file=sys.stderr)
        return None


def microphones():
    """[(ід, назва)] джерел звуку, без «моніторів» виходу."""
    result = subprocess.run(["pactl", "-f", "json", "list", "sources"], capture_output=True, text=True,
                            errors="replace")
    try:
        import json
        return [(s["name"], s.get("description") or s["name"]) for s in json.loads(result.stdout)
                if not s["name"].endswith(".monitor")]
    except (ValueError, KeyError):
        return []


def read_selection():
    r = subprocess.run(["wl-paste", "--primary", "--no-newline", "--type", "text"],
                       capture_output=True, timeout=3)
    return r.stdout.decode(errors="replace").strip() if r.returncode == 0 else ""


def stop_recording(process):
    if process.processId():  # 0 — запис уже завершився, а kill(0) убив би і нас самих
        os.kill(process.processId(), signal.SIGINT)  # pw-record дописує заголовок WAV


def record_command(path, microphone=""):
    target = ["--target", microphone] if microphone else []
    return "pw-record", ["--rate", "16000", "--channels", "1", *target, path]


def key_code(shortcut):
    """'Ctrl+Alt+PgUp' → код Qt, яким користується KDE."""
    from PyQt6.QtGui import QKeySequence
    sequence = QKeySequence(shortcut, QKeySequence.SequenceFormat.PortableText)
    return sequence[0].toCombined() if sequence.count() == 1 else 0


def _accel(method, signature, *args):
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    reply = bus.call_sync("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel", method,
                          GLib.Variant(signature, args), None, Gio.DBusCallFlags.NONE, -1, None)
    return reply.unpack()


def hotkey_owner(shortcut):
    """Назва чужої дії, що вже тримає клавішу, або порожньо."""
    if not KDE:
        return ""  # GNOME сам покаже конфлікт у вікні дозволу на клавіші
    owner = _accel("action", "(i)", key_code(shortcut))[0]
    if not owner or not owner[0] or owner[0].startswith("vibechatting"):
        return ""
    return f"{owner[2] or owner[0]}: {owner[3] or owner[1]}"


def apply_hotkeys(hotkeys):
    if not KDE:  # служба сама візьме клавіші з налаштувань, а система спитає дозвіл
        subprocess.run(["systemctl", "--user", "restart", SERVICE_UNIT], capture_output=True)
        return
    apps = config.APP_DIR.parent / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    for mode, name in config.HOTKEY_NAMES.items():
        # Диктуванню ярлик не потрібен: клавішу тримає служба hotkey.py, бо лише так видно відпускання.
        shortcut = "none" if mode == "dictate" else hotkeys[mode]
        desktop = f"vibechatting-{mode}.desktop"
        (apps / desktop).write_text(
            f"[Desktop Entry]\nType=Application\nName={tr(name)}\n"
            f'Exec=/usr/bin/python3 "{Path(__file__).with_name("vibechatting.py")}" {mode}\n'
            f"Icon=accessories-dictionary\nNoDisplay=true\nStartupNotify=false\nX-KDE-Shortcuts={shortcut}\n",
            encoding="utf-8")
        subprocess.run(["kwriteconfig6", "--file", "kglobalshortcutsrc", "--group", "services",
                        "--group", desktop, "--key", "_launch", shortcut], check=True)
    subprocess.run(["kbuildsycoca6"], capture_output=True)
    # Служба клавіш KDE пам'ятає старе призначення, тому оновлюємо його й напряму.
    for mode in config.HOTKEY_NAMES:
        code = 0 if mode == "dictate" else key_code(hotkeys[mode])
        try:
            _accel("setForeignShortcutKeys", "(asa(ai))",
                   [f"vibechatting-{mode}.desktop", "_launch", "", ""], [([code, 0, 0, 0],)])
        except Exception:
            pass  # дії ще не зареєстровано: KDE візьме клавішу з файлу
    subprocess.run(["systemctl", "--user", "restart", SERVICE_UNIT], capture_output=True)


def setup():
    """Для встановлення пакетом (.deb, .rpm, AUR): усе, що залежить від користувача, робиться при запуску."""
    if not str(Path(__file__).resolve()).startswith("/usr/"):
        return  # встановлено через install.sh: він усе зробив сам
    config.CONFIG.mkdir(parents=True, exist_ok=True)
    for name in ("rules.md", "presets.json"):
        if not (config.CONFIG / name).exists():
            (config.CONFIG / name).write_bytes(Path(__file__).with_name(name).read_bytes())
    subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)
    subprocess.run(["systemctl", "--user", "enable", SERVICE_UNIT], capture_output=True)
    apply_hotkeys(config.load()["hotkeys"])


if __name__ == "__main__":
    if sys.argv[1:] != ["apply"]:
        sys.exit("Використання: linux.py apply")
    apply_hotkeys(config.load()["hotkeys"])
