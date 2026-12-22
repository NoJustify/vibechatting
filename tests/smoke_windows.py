"""Швидка перевірка Windows-модулів без мікрофона та чату. Запускається в CI на windows-latest."""
import ctypes
import os
import sys
import tempfile
from pathlib import Path

assert sys.platform == "win32"
sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ["APPDATA"] = tempfile.mkdtemp()

from PyQt6.QtWidgets import QApplication  # noqa: E402

import config  # noqa: E402
import settings  # noqa: E402
import system  # noqa: E402
import vibechatting  # noqa: E402,F401
from system import keys  # noqa: E402

for text in ("привіт, world 👋\nдругий рядок", ""):
    keys.clipboard_set(text, sensitive=True)
    assert (keys.clipboard_get() or "") == text, keys.clipboard_get()

# Збереження й повернення всіх форматів буфера.
custom = ctypes.windll.user32.RegisterClipboardFormatW("vibechatting-test")
keys.clipboard_restore([(custom, b"\x00\x01data"), (keys.CF_UNICODETEXT, "привіт\0".encode("utf-16-le"))])
saved = keys.clipboard_save()
keys.clipboard_set("інше")
keys.clipboard_restore(saved)
assert keys.clipboard_get() == "привіт" and dict(keys.clipboard_save())[custom].startswith(b"\x00\x01data")

assert ctypes.sizeof(keys.INPUT) == (40 if sys.maxsize > 2**32 else 28)
for shortcut in config.DEFAULTS["hotkeys"].values():
    assert system.key_code(shortcut), shortcut
assert not system.key_code("Ctrl+Nope")
assert system.hotkey_owner("Ctrl+Alt+Shift+F11") == ""

app = QApplication(sys.argv)
window = settings.Settings()
window.show()
app.processEvents()
assert window.hotkeys() == config.DEFAULTS["hotkeys"]
window.close()
print("OK")
