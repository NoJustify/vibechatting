#!/usr/bin/env python3
"""Моделі розпізнавання мови. `models.py <ід>` ставить бібліотеки (якщо треба) та завантажує модель."""
import subprocess
import sys
import venv

from config import APP_DIR, VENV_PYTHON
from i18n import tr

MODELS = {
    "parakeet-uk": {
        "name": "Parakeet UK", "repo": "ihnatov-yuri/parakeet-tdt-0.6b-v3-uk", "revision": "5c4bcfa",
        "size": "≈2,5 ГБ", "kind": "parakeet",
        "about": "Українська з англійськими словами. Швидка на процесорі."},
    "whisper-turbo": {
        "name": "Whisper large-v3 turbo", "repo": "openai/whisper-large-v3-turbo", "revision": "main",
        "size": "≈1,6 ГБ", "kind": "whisper",
        "about": "Англійські слова часто пише кирилицею. Повільніша."},
}


def folder(model):
    return APP_DIR / "models" / model


def libraries_ready():
    return VENV_PYTHON.exists() and all(
        any((APP_DIR / "venv").glob(f"[Ll]ib*/**/site-packages/{name}")) for name in ("torch", "transformers"))


def installed(model):
    return model in MODELS and libraries_ready() and (folder(model) / "model.safetensors").exists()


def install(model):
    info = MODELS[model]

    def python(*args):
        subprocess.run([str(VENV_PYTHON), *args], check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    if not libraries_ready():
        print(tr("Встановлюю бібліотеки (PyTorch, Transformers)…"), flush=True)
        if not VENV_PYTHON.exists():
            venv.create(APP_DIR / "venv", with_pip=True)
        python("-m", "pip", "install", "-q", "torch", "--index-url", "https://download.pytorch.org/whl/cpu")
        python("-m", "pip", "install", "-q", "transformers", "accelerate")
    print(tr("Завантажую {} ({})…").format(info["name"], tr(info["size"])), flush=True)
    # Лише те, що потрібно transformers: без копій ваг в інших форматах.
    python("-c", "import sys; from huggingface_hub import snapshot_download\n"
                 "snapshot_download(sys.argv[1], revision=sys.argv[2], local_dir=sys.argv[3],"
                 " allow_patterns=['*.json', '*.txt', 'model.safetensors'])",
           info["repo"], info["revision"], str(folder(model)))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in MODELS:
        sys.exit(f"Використання: models.py {'|'.join(MODELS)}")
    install(sys.argv[1])
