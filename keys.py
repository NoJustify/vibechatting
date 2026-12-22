"""Натискання Ctrl+A / C / V через портал KDE (XDG RemoteDesktop) та захоплення тексту з поля вводу.

Перший запуск показує системний запит на керування клавіатурою; далі дозвіл пам'ятається.
"""
import os
import subprocess
import time
import uuid
from pathlib import Path

from gi.repository import Gio, GLib

import portal

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "vibechatting"
TOKEN = CONFIG / "portal_token"
BUS = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.RemoteDesktop"

# Коди клавіш evdev.
CTRL, A, C, V = 29, 30, 46, 47
RELEASE_DELAY = 0.6  # щоб ви встигли відпустити Ctrl+Alt


class Keyboard:
    def __init__(self, token_file=TOKEN):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        portal.register(self.bus)
        created = self._request("CreateSession", "(a{sv})", [],
                                {"session_handle_token": GLib.Variant("s", "p" + uuid.uuid4().hex)})
        self.session = created["session_handle"]
        options = {"types": GLib.Variant("u", 1), "persist_mode": GLib.Variant("u", 2)}
        if token_file.exists():
            options["restore_token"] = GLib.Variant("s", token_file.read_text().strip())
        self._request("SelectDevices", "(oa{sv})", [self.session], options)
        started = self._request("Start", "(osa{sv})", [self.session, ""], {})
        if not started.get("devices", 0) & 1:
            raise RuntimeError("доступ до клавіатури не надано")
        if started.get("restore_token"):
            CONFIG.mkdir(parents=True, exist_ok=True)
            token_file.write_text(started["restore_token"])

    def _request(self, method, signature, args, options):
        """Виклик порталу: результат приходить окремим сигналом Response."""
        token = "p" + uuid.uuid4().hex
        sender = self.bus.get_unique_name()[1:].replace(".", "_")
        path = f"{PATH}/request/{sender}/{token}"
        loop, reply = GLib.MainLoop(), []

        def on_response(_bus, _sender, _path, _iface, _signal, params):
            reply.append(params.unpack())
            loop.quit()

        sub = self.bus.signal_subscribe(BUS, "org.freedesktop.portal.Request", "Response", path,
                                        None, Gio.DBusSignalFlags.NONE, on_response)
        timer = GLib.timeout_add_seconds(60, loop.quit)
        try:
            options = {**options, "handle_token": GLib.Variant("s", token)}
            self.bus.call_sync(BUS, PATH, IFACE, method, GLib.Variant(signature, (*args, options)),
                               None, Gio.DBusCallFlags.NONE, -1, None)
            loop.run()
        finally:
            self.bus.signal_unsubscribe(sub)
            if reply:
                GLib.source_remove(timer)
        if not reply or reply[0][0] != 0:
            raise RuntimeError(f"портал відхилив {method}")
        return reply[0][1]

    def _key(self, code, pressed):
        self.bus.call_sync(BUS, PATH, IFACE, "NotifyKeyboardKeycode",
                           GLib.Variant("(oa{sv}iu)", (self.session, {}, code, int(pressed))),
                           None, Gio.DBusCallFlags.NONE, -1, None)

    def ctrl(self, code):
        self._key(CTRL, True)
        try:
            self._key(code, True)
            self._key(code, False)
        finally:
            self._key(CTRL, False)
        time.sleep(0.15)


def clipboard_get():
    r = subprocess.run(["wl-paste", "--no-newline", "--type", "text"], capture_output=True, timeout=3)
    return r.stdout.decode(errors="replace") if r.returncode == 0 else None


def clipboard_set(text, sensitive=False):
    args = ["wl-copy"] + (["--sensitive"] if sensitive else [])
    subprocess.run(args, input=text.encode(), timeout=3)


def clipboard_save():
    """Вміст буфера як (тип, байти, секретний) або None, якщо він порожній чи не читається.

    wl-copy вміє віддавати лише один тип, тому беремо головний: файли, текст або картинку.
    """
    try:
        listed = subprocess.run(["wl-paste", "--list-types"], capture_output=True, timeout=3)
        types = listed.stdout.decode(errors="replace").splitlines() if listed.returncode == 0 else []
        if not types:
            return None
        files = [t for t in types if t == "text/uri-list"]
        text = [t for t in types if t.startswith("text/plain") or t == "UTF8_STRING"]
        images = sorted((t for t in types if t.startswith("image/")), key=lambda t: t != "image/png")
        kind = (files + text + images + types)[0]
        result = subprocess.run(["wl-paste", "--no-newline", "--type", kind], capture_output=True, timeout=3)
    except subprocess.TimeoutExpired:
        return None
    return (kind, result.stdout, "x-kde-passwordManagerHint" in types) if result.returncode == 0 else None


def clipboard_restore(saved):
    if saved is None:
        subprocess.run(["wl-copy", "--clear"], timeout=3)
        return
    kind, data, secret = saved
    args = ["wl-copy"] + (["--sensitive"] if secret else [])  # паролі не мають потрапити в історію
    if not (kind.startswith("text/plain") or kind == "UTF8_STRING"):
        args += ["--type", kind]
    subprocess.run(args, input=data, timeout=3)


def grab(keyboard, delay=RELEASE_DELAY):
    """Повертає (текст, чи_взято_все_поле). Виділене має пріоритет; інакше Ctrl+A, Ctrl+C.

    Буфер обміну після цього відновлюється.
    """
    time.sleep(delay)
    before = clipboard_save()
    marker = "vibechatting-" + uuid.uuid4().hex
    clipboard_set(marker, sensitive=True)

    def copied():
        keyboard.ctrl(C)
        text = clipboard_get()
        return "" if text in (None, marker) else text.strip()

    try:
        text, whole = copied(), False
        if not text:
            keyboard.ctrl(A)
            text, whole = copied(), True
    finally:
        clipboard_restore(before)
    return text, whole


def copy_selection(keyboard, delay=RELEASE_DELAY):
    """Те, що виділено у вікні просто зараз, або порожньо. Буфер обміну відновлюється.

    Primary selection для цього не годиться: вона пам'ятає й давно зняте виділення.
    """
    time.sleep(delay)
    before = clipboard_save()
    marker = "vibechatting-" + uuid.uuid4().hex
    clipboard_set(marker, sensitive=True)
    try:
        keyboard.ctrl(C)
        text = clipboard_get()
    finally:
        clipboard_restore(before)
    return "" if text in (None, marker) else text.strip()


def paste(keyboard, whole):
    """Вставляє буфер у поле, з якого брали текст, замінюючи його. Enter не натискає."""
    time.sleep(0.4)  # вікно перекладача має закритися, а фокус повернутися в чат
    if whole:
        keyboard.ctrl(A)
    keyboard.ctrl(V)
