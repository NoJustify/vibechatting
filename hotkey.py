#!/usr/bin/env python3
"""Фонова служба: поки тримаєте клавішу диктування, триває диктування.

Ярлики .desktop у KDE не повідомляють про відпускання клавіш, тому реєструємо клавішу самі.
Відпускання передаємо запису, закриваючи його stdin.
"""
import subprocess
import sys
from pathlib import Path

from gi.repository import Gio, GLib

import config
from i18n import tr
import linux

KEY = linux.key_code(config.load()["hotkeys"]["dictate"])
ACTION = ["vibechatting", "dictate", "VibeChatting", tr("Диктування (тримати)")]
SERVICE = "org.kde.kglobalaccel"

bus = Gio.bus_get_sync(Gio.BusType.SESSION)
child = None


def call(method, signature, *args):
    bus.call_sync(SERVICE, "/kglobalaccel", "org.kde.KGlobalAccel", method,
                  GLib.Variant(signature, args), None, Gio.DBusCallFlags.NONE, -1, None)


def pressed():
    global child
    if child is None or child.poll() is not None:
        child = subprocess.Popen([sys.executable, str(Path(__file__).with_name("vibechatting.py")), "dictate"],
                                 stdin=subprocess.PIPE)


def released():
    if child and not child.stdin.closed:
        child.stdin.close()


def on_signal(_bus, _sender, _path, _iface, name, params):
    if params[1] == ACTION[1]:
        (pressed if name == "globalShortcutPressed" else released)()


call("doRegister", "(as)", ACTION)
call("setShortcutKeys", "(asa(ai)u)", ACTION, [([KEY, 0, 0, 0],)], 2 | 4)  # SetPresent | NoAutoloading
for signal_name in ("globalShortcutPressed", "globalShortcutReleased"):
    bus.signal_subscribe(SERVICE, "org.kde.kglobalaccel.Component", signal_name, "/component/vibechatting",
                         None, Gio.DBusSignalFlags.NONE, on_signal)
GLib.MainLoop().run()
