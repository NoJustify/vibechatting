"""Заміряє розпізнавання на процесорі чи відеокарті. speedtest.py cpu|gpu → JSON у stdout.

Звук штучний: міряємо лише швидкість, не точність.
"""
import json
import sys
import time

import numpy as np

import models
from parakeet import Parakeet


def signal(seconds):
    t = np.arange(int(seconds * 16000)) / 16000
    tone = 0.3 * np.sin(2 * np.pi * (200 + 150 * np.sin(2 * np.pi * 3 * t)) * t) * (np.sin(2 * np.pi * 2 * t) > 0)
    return (tone + np.random.default_rng(1).standard_normal(len(t)) * 0.005).astype(np.float32)


gpu = sys.argv[1] == "gpu"
start = time.perf_counter()
model = Parakeet(models.folder("parakeet-uk"), gpu=gpu)
load = time.perf_counter() - start
if gpu and not model.on_gpu:
    sys.exit("відеокарта недоступна")
model(signal(3))  # як під час диктування: перші проміжні запити вже відбулись
result = {"load": load}
for seconds in (10, 30):
    start = time.perf_counter()
    model(signal(seconds))  # нова довжина, як у справжнього запису
    result[str(seconds)] = time.perf_counter() - start
print(json.dumps(result))
