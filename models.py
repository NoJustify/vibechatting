#!/usr/bin/env python3
"""Моделі розпізнавання мови. `models.py <ід>` ставить бібліотеки (якщо треба) та завантажує модель."""
import shutil
import subprocess
import sys
import venv
from pathlib import Path

from config import APP_DIR, VENV_PYTHON
from i18n import tr

MODELS = {
    "parakeet-uk": {
        "name": "Parakeet UK", "repo": "ihnatov-yuri/parakeet-tdt-0.6b-v3-uk", "revision": "5c4bcfa",
        "size": "≈2,5 ГБ", "kind": "onnx",
        "about": "Українська з англійськими словами. Швидка на процесорі."},
    "whisper-turbo": {
        "name": "Whisper large-v3 turbo", "repo": "openai/whisper-large-v3-turbo", "revision": "main",
        "size": "≈1,6 ГБ", "kind": "whisper",
        "about": "Англійські слова часто пише кирилицею. Повільніша."},
}


def folder(model):
    return APP_DIR / "models" / model


# Бібліотеки для роботи кожного виду моделі.
PACKAGES = {"onnx": ["onnxruntime", "numpy", "tokenizers<1"], "whisper": ["torch", "transformers", "accelerate"]}
TORCH_INDEX = "https://download.pytorch.org/whl/cpu"


def libraries_ready(kind):
    return VENV_PYTHON.exists() and all(
        any((APP_DIR / "venv").glob(f"[Ll]ib*/**/site-packages/{name.split('<')[0]}")) for name in PACKAGES[kind])


def installed(model):
    if model not in MODELS:
        return False
    kind = MODELS[model]["kind"]
    weights = "encoder.onnx.data" if kind == "onnx" else "model.safetensors"
    return libraries_ready(kind) and (folder(model) / weights).exists()


def run(python, *args):
    subprocess.run([str(python), *args], check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def pip(python, *packages):
    if "torch" in packages:  # окремо: лише збірка для процесора, без CUDA
        run(python, "-m", "pip", "install", "-q", "torch", "--index-url", TORCH_INDEX)
        packages = [p for p in packages if p != "torch"]
    run(python, "-m", "pip", "install", "-q", *packages)


def download(python, info, target):
    print(tr("Завантажую {} ({})…").format(info["name"], tr(info["size"])), flush=True)
    # Лише те, що потрібно: без копій ваг в інших форматах.
    run(python, "-c", "import sys; from huggingface_hub import snapshot_download\n"
                      "snapshot_download(sys.argv[1], revision=sys.argv[2], local_dir=sys.argv[3],"
                      " allow_patterns=['*.json', '*.txt', 'model.safetensors'])",
        info["repo"], info["revision"], str(target))


def convert(info, target):
    """Готової ONNX-версії моделі ніде не викладено: робимо її тут, у тимчасовому середовищі з PyTorch."""
    workshop, source = APP_DIR / "convert", APP_DIR / "models/source"
    python = workshop / VENV_PYTHON.relative_to(APP_DIR / "venv")
    print(tr("Готую перетворення моделі (тимчасово ≈2 ГБ бібліотек)…"), flush=True)
    venv.create(workshop, with_pip=True)
    pip(python, "torch", "transformers", "onnx", "onnxscript", "onnxruntime")
    download(python, info, source)
    print(tr("Перетворюю модель (кілька хвилин)…"), flush=True)
    result = target.with_name(target.name + ".tmp")
    run(python, str(Path(__file__).with_name("convert.py")), str(source), str(result))
    target.mkdir(parents=True, exist_ok=True)
    for file in result.iterdir():
        file.replace(target / file.name)
    for leftover in (result, source, workshop):
        shutil.rmtree(leftover, ignore_errors=True)


def gpu_ready():
    return VENV_PYTHON.exists() and any((APP_DIR / "venv").glob("[Ll]ib*/**/site-packages/onnxruntime_webgpu*"))


def install_gpu():
    """Заміняє onnxruntime на збірку з підтримкою відеокарти (процесор вона теж уміє)."""
    print(tr("Встановлюю підтримку відеокарти…"), flush=True)
    run(VENV_PYTHON, "-m", "pip", "uninstall", "-q", "-y", "onnxruntime")
    pip(VENV_PYTHON, "onnxruntime-webgpu")


def install(model):
    info = MODELS[model]
    kind = info["kind"]
    if not libraries_ready(kind):
        print(tr("Встановлюю бібліотеки…"), flush=True)
        if not VENV_PYTHON.exists():
            venv.create(APP_DIR / "venv", with_pip=True)
        pip(VENV_PYTHON, *PACKAGES[kind])
    if installed(model):
        return
    if kind == "onnx":
        convert(info, folder(model))
    else:
        download(VENV_PYTHON, info, folder(model))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in [*MODELS, "gpu"]:
        sys.exit(f"Використання: models.py {'|'.join(MODELS)}|gpu")
    install_gpu() if sys.argv[1] == "gpu" else install(sys.argv[1])
