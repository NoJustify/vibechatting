"""Виклики XDG-порталу та гарячі клавіші через нього (GNOME та інші не-KDE середовища)."""
import uuid

from gi.repository import Gio, GLib

BUS, PATH = "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop"
# Назви клавіш XDG (як у xkb), коли вони відрізняються від назв Qt.
KEYSYMS = {"PgUp": "Page_Up", "PgDown": "Page_Down", "Space": "space", "Ins": "Insert", "Del": "Delete"}
MODIFIERS = {"Ctrl": "CTRL", "Alt": "ALT", "Shift": "SHIFT", "Meta": "LOGO"}


def trigger(shortcut):
    """'Ctrl+Alt+PgUp' → 'CTRL+ALT+Page_Up'."""
    *modifiers, key = shortcut.split("+")
    return "+".join([MODIFIERS[m] for m in modifiers] + [KEYSYMS.get(key, key.lower() if len(key) == 1 else key)])


_registered = False


def register(bus):
    """Називає програму порталу; викликати до першого звернення до нього.

    Інакше ім'я залежить від того, хто нас запустив (у кожної гарячої клавіші своє, у диктування порожнє),
    а дозвіл на керування клавіатурою прив'язаний до імені, тому система перепитує.
    """
    global _registered
    if _registered:
        return
    _registered = True
    try:  # ім'я має збігатися з vibechatting.desktop
        bus.call_sync(BUS, PATH, "org.freedesktop.host.portal.Registry", "Register",
                      GLib.Variant("(sa{sv})", ("vibechatting", {})), None, Gio.DBusCallFlags.NONE, -1, None)
    except GLib.Error as e:
        print(f"vibechatting: реєстрація в порталі: {e.message}")


def request(bus, interface, method, signature, args, options, timeout=120):
    """Виклик порталу: результат приходить окремим сигналом Response."""
    register(bus)
    token = "p" + uuid.uuid4().hex
    sender = bus.get_unique_name()[1:].replace(".", "_")
    path = f"{PATH}/request/{sender}/{token}"
    loop, reply = GLib.MainLoop(), []

    def on_response(*arguments):
        reply.append(arguments[-1].unpack())
        loop.quit()

    subscription = bus.signal_subscribe(BUS, "org.freedesktop.portal.Request", "Response", path,
                                        None, Gio.DBusSignalFlags.NONE, on_response)
    timer = GLib.timeout_add_seconds(timeout, loop.quit)
    try:
        options = {**options, "handle_token": GLib.Variant("s", token)}
        bus.call_sync(BUS, PATH, f"org.freedesktop.portal.{interface}", method,
                      GLib.Variant(signature, (*args, options)), None, Gio.DBusCallFlags.NONE, -1, None)
        loop.run()
    finally:
        bus.signal_unsubscribe(subscription)
        if reply:
            GLib.source_remove(timer)
    if not reply or reply[0][0] != 0:
        raise RuntimeError(f"портал відхилив {method}")
    return reply[0][1]


def listen_hotkeys(shortcuts, pressed, released):
    """shortcuts: {режим: (клавіша, опис)}. Нескінченний цикл; система спитає дозвіл на клавіші."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    session = request(bus, "GlobalShortcuts", "CreateSession", "(a{sv})", [],
                      {"session_handle_token": GLib.Variant("s", "s" + uuid.uuid4().hex)})["session_handle"]
    # Клавіша входить в ідентифікатор: інакше після зміни в налаштуваннях система лишить стару.
    ids = {f"{mode}-{''.join(c for c in shortcut if c.isalnum())}": mode for mode, (shortcut, _) in shortcuts.items()}
    bindings = [(name, {"description": GLib.Variant("s", shortcuts[mode][1]),
                        "preferred_trigger": GLib.Variant("s", trigger(shortcuts[mode][0]))})
                for name, mode in ids.items()]

    def on_signal(_bus, _sender, _path, _iface, signal_name, parameters):
        mode = ids.get(parameters[1])
        if mode:
            (pressed if signal_name == "Activated" else released)(mode)

    for signal_name in ("Activated", "Deactivated"):
        bus.signal_subscribe(BUS, "org.freedesktop.portal.GlobalShortcuts", signal_name, PATH,
                             None, Gio.DBusSignalFlags.NONE, on_signal)
    request(bus, "GlobalShortcuts", "BindShortcuts", "(oa(sa{sv})sa{sv})", [session, bindings, ""], {})
    GLib.MainLoop().run()


def screenshot_uri():
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    return request(bus, "Screenshot", "Screenshot", "(sa{sv})", [""],
                   {"interactive": GLib.Variant("b", False)}, timeout=30)["uri"]
