"""Локальне розпізнавання мови моделлю з налаштувань. Запускається з venv додатка.

Завантажує модель, поки ви говорите; потім читає зі stdin шлях до WAV і друкує JSON.
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np

import config
import models

# Довгий запис ділимо на шматки, щоб не з'їсти всю пам'ять.
CHUNK = 30 * 16000

name = config.load()["model"]
kind, path = models.MODELS[name]["kind"], models.folder(name)


def load():
    """Повертає функцію «звук → текст» для вибраної моделі."""
    if kind == "onnx":
        from parakeet import Parakeet
        return Parakeet(path, gpu=config.load()["device"] == "gpu")
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
    processor = AutoProcessor.from_pretrained(path, local_files_only=True)
    model = AutoModelForSpeechSeq2Seq.from_pretrained(path, local_files_only=True, dtype=torch.float32).eval()

    def run(audio):
        inputs = processor(audio, sampling_rate=16000, return_tensors="pt")
        with torch.inference_mode():
            output = model.generate(**inputs, return_dict_in_generate=True, language="uk", task="transcribe")
        return processor.batch_decode(output.sequences, skip_special_tokens=True)[0].strip()

    return run


model = load()


def cut_points(audio):
    """Межі шматків: ріжемо в найтихішому місці останніх п'яти секунд."""
    start = 0
    while len(audio) - start > CHUNK:
        tail = audio[start + CHUNK - 5 * 16000:start + CHUNK]
        quiet = np.convolve(np.abs(tail), np.ones(3200), "valid").argmin() + 1600
        end = start + CHUNK - 5 * 16000 + int(quiet)
        yield start, end
        start = end
    yield start, len(audio)


def transcribe(audio):
    # Тиша або випадковий дотик до клавіш.
    if len(audio) < 4800 or np.abs(audio).max() < 0.01:
        return ""
    return model(audio)


done = {}  # готові шматки довгого запису, щоб не розпізнавати їх щоразу наново


def read_audio(path):
    """Читає WAV, який pw-record ще пише: довжина в заголовку тоді ще не проставлена."""
    data = Path(path).read_bytes()
    start = data.find(b"data", 12)
    body = data[start + 8:] if start >= 0 else b""
    return np.frombuffer(body[:len(body) // 2 * 2], np.int16).astype(np.float32) / 32768


def recognize(audio):
    parts = []
    for a, b in cut_points(audio):
        text = done.get((a, b))
        if text is None:
            text = transcribe(audio[a:b])
            if b < len(audio):
                done[a, b] = text
        parts.append(text)
    return " ".join(filter(None, parts))


# "partial <шлях>" — проміжний текст під час запису (у stderr); "<шлях>" — остаточний.
for line in sys.stdin:
    line = line.rstrip("\n")
    if line.startswith("partial "):
        print("PARTIAL " + json.dumps(recognize(read_audio(line[8:])), ensure_ascii=False),
              file=sys.stderr, flush=True)
    elif line:
        with wave.open(line, "rb") as f:
            assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (16000, 1, 2), "потрібен WAV 16 кГц, моно, 16 біт"
        print(json.dumps({"text": recognize(read_audio(line))}, ensure_ascii=False))
        break
