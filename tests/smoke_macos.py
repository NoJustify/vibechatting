"""Швидка перевірка macOS-модулів без мікрофона та чату. Запускається в CI на macos-latest."""
import os
import sys
import tempfile
from pathlib import Path

assert sys.platform == "darwin"
sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ["HOME"] = tempfile.mkdtemp()

from PyQt6.QtWidgets import QApplication  # noqa: E402

import config  # noqa: E402
import settings  # noqa: E402
import system  # noqa: E402
import vibechatting  # noqa: E402,F401
from system import keys  # noqa: E402

for text in ("привіт, world 👋\nдругий рядок", ""):
    keys.clipboard_set(text)
    assert (keys.clipboard_get() or "") == text, keys.clipboard_get()

# Збереження й повернення всіх типів буфера.
content = [[(b"public.png", b"\x89PNG\x00data")]]
keys.clipboard_restore(content)
saved = keys.clipboard_save()
keys.clipboard_set("інше")
keys.clipboard_restore(saved)
assert dict(keys.clipboard_save()[0])[b"public.png"] == content[0][0][1], keys.clipboard_save()

for shortcut in config.DEFAULTS["hotkeys"].values():
    assert system.key_code(shortcut), shortcut
assert not system.key_code("Ctrl+Nope")

app = QApplication(sys.argv)
errors = []
system.start_hotkeys(app, errors.append)  # реєстрація через Carbon
app.processEvents()
assert not errors, errors
window = settings.Settings()
window.show()
app.processEvents()
assert window.hotkeys() == config.DEFAULTS["hotkeys"]
window.close()
print("OK")
