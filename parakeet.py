"""Parakeet TDT на onnxruntime: лише numpy, onnxruntime і tokenizers (без PyTorch)."""
from pathlib import Path
import numpy as np
import onnxruntime
from tokenizers import Tokenizer

BLANK, VOCAB = 8192, 8193


class Parakeet:
    def __init__(self, folder, threads=8, gpu=False):
        folder = Path(folder)
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        def load(name, providers=()):
            return onnxruntime.InferenceSession(str(folder / f"{name}.onnx"), options,
                                                providers=[*providers, "CPUExecutionProvider"])

        # На відеокарту — лише енкодер: декодер робить тисячі дрібних кроків, і пересилання з'їло б виграш.
        gpu = gpu and "WebGpuExecutionProvider" in onnxruntime.get_available_providers()
        self.encoder = load("encoder", ["WebGpuExecutionProvider"] if gpu else [])
        self.decoder, self.joint = load("decoder"), load("joint")
        self.on_gpu = "WebGpuExecutionProvider" in self.encoder.get_providers()
        self.mel = np.load(folder / "mel.npy")
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))

    def features(self, audio):
        audio = audio.astype(np.float32)
        length = len(audio) // 160
        x = np.concatenate([audio[:1], audio[1:] - np.float32(0.97) * audio[:-1]])
        x = np.pad(x, 256)
        window = np.pad((0.5 - 0.5 * np.cos(2 * np.pi * np.arange(400) / 399)).astype(np.float32), 56)
        frames = np.lib.stride_tricks.sliding_window_view(x, 512)[::160]
        power = (np.abs(np.fft.rfft(frames * window, axis=1)) ** 2).astype(np.float32)
        mel = np.log(power @ self.mel.T + np.float32(2 ** -24))
        valid = mel[:length]
        mel = (mel - valid.mean(0)) / (valid.std(0, ddof=1) + np.float32(1e-5))
        mel[length:] = 0
        mask = np.arange(len(mel)) < length
        return mel[None].astype(np.float32), mask[None]

    def tokens(self, audio):
        features, mask = self.features(audio)
        encoded, length = self.encoder.run(None, {"features": features, "mask": mask})
        state = np.zeros((2, 1, 640), np.float32)

        def predict(token, h, c):
            return self.decoder.run(None, {"token": np.array([[token]]), "h": h, "c": c})

        output, h, c = predict(BLANK, state, state)
        result, step, at_step = [], 0, 0
        while step < int(length[0]):
            logits = self.joint.run(None, {"encoder": encoded[:, step:step + 1], "decoder": output})[0].reshape(-1)
            token, duration = int(logits[:VOCAB].argmax()), int(logits[VOCAB:].argmax())
            if token != BLANK:
                result.append(token)
                output, h, c = predict(token, h, c)
                at_step += 1
                if at_step >= 10:  # запобіжник від зациклення на одному кадрі
                    duration = max(duration, 1)
            elif duration == 0:
                duration = 1
            if duration:
                step, at_step = step + duration, 0
        return result

    def __call__(self, audio):
        return self.tokenizer.decode(self.tokens(audio), skip_special_tokens=True).strip()
