#!/usr/bin/env python3
"""Фонова служба гарячих клавіш.

KDE: перекладачем керують ярлики .desktop, але вони не повідомляють про відпускання клавіш,
тому клавішу диктування реєструємо самі.
GNOME та інші: усі клавіші тримаємо тут, через портал GlobalShortcuts.
Відпускання клавіші диктування передаємо запису через його stdin (див. hold.py).
"""
import subprocess
import sys
from pathlib import Path

from gi.repository import Gio, GLib

import config
from hold import HoldToTalk
from i18n import tr
import linux

SCRIPT = str(Path(__file__).with_name("vibechatting.py"))
talk = HoldToTalk([sys.executable, SCRIPT, "dictate"])


def pressed(mode):
    if mode == "dictate":
        talk.press()
    else:
        subprocess.Popen([sys.executable, SCRIPT, mode])


def released(mode):
    if mode == "dictate":
        talk.release()


def kde():
    service = "org.kde.kglobalaccel"
    action = ["vibechatting", "dictate", "VibeChatting", tr("Диктування (тримати)")]
    key = linux.key_code(config.load()["hotkeys"]["dictate"])
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)

    def call(method, signature, *args):
        bus.call_sync(service, "/kglobalaccel", "org.kde.KGlobalAccel", method,
                      GLib.Variant(signature, args), None, Gio.DBusCallFlags.NONE, -1, None)

    def on_signal(_bus, _sender, _path, _iface, name, params):
        if params[1] == action[1]:
            (pressed if name == "globalShortcutPressed" else released)("dictate")

    call("doRegister", "(as)", action)
    call("setShortcutKeys", "(asa(ai)u)", action, [([key, 0, 0, 0],)], 2 | 4)  # SetPresent | NoAutoloading
    for signal_name in ("globalShortcutPressed", "globalShortcutReleased"):
        bus.signal_subscribe(service, "org.kde.kglobalaccel.Component", signal_name, "/component/vibechatting",
                             None, Gio.DBusSignalFlags.NONE, on_signal)
    GLib.MainLoop().run()


if __name__ == "__main__":
    if linux.KDE:
        kde()
    else:
        import portal
        hotkeys = config.load()["hotkeys"]
        portal.listen_hotkeys({mode: (hotkeys[mode], tr(name)) for mode, name in config.HOTKEY_NAMES.items()},
                              pressed, released)
