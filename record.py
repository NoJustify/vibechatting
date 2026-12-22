"""Запис мікрофона у WAV 16 кГц (Windows; у Linux це робить pw-record). Зупиняється, коли закрито stdin.

record.py <шлях> [назва мікрофона]
"""
import sys
import wave

import sounddevice

path, device = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "") or None
with open(path, "wb") as file, wave.open(file, "wb") as out:
    out.setnchannels(1)
    out.setsampwidth(2)
    out.setframerate(16000)

    def write(data, *_):
        out.writeframesraw(bytes(data))
        file.flush()  # dictate.py читає файл під час запису

    with sounddevice.RawInputStream(samplerate=16000, channels=1, dtype="int16", device=device, callback=write):
        sys.stdin.read()
