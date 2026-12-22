"""Спільні шляхи та налаштування. Не залежить від операційної системи, крім вибору тек."""
import json
import os
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "vibechatting"
APP_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "vibechatting"
VENV_PYTHON = APP_DIR / "venv/bin/python"
SETTINGS = CONFIG / "settings.json"

# Порядок важливий: так клавіші показуються у вікні.
HOTKEY_NAMES = {"mine": "Перекласти моє повідомлення",
                "theirs": "Перекласти чуже і відповісти",
                "dictate": "Диктування (тримати)"}
DEFAULTS = {"hotkeys": {"mine": "Ctrl+Alt+PgUp", "theirs": "Ctrl+Alt+PgDown", "dictate": "Alt+Space"},
            "model": "parakeet-uk", "microphone": ""}


def load():
    try:
        saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        saved = saved if isinstance(saved, dict) else {}
    except (OSError, ValueError):
        saved = {}
    return {**DEFAULTS, **saved, "hotkeys": {**DEFAULTS["hotkeys"], **saved.get("hotkeys", {})}}


def save(settings):
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
