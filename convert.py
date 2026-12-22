"""Перетворює модель Parakeet (формат Transformers) на ONNX зі стиснутими до 8 біт вагами енкодера.

convert.py <тека моделі> <тека результату>   — потрібні torch, transformers, onnx, onnxscript, onnxruntime.
"""
import logging
import shutil
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np
import onnx
import torch
from onnxruntime.quantization.matmul_nbits_quantizer import MatMulNBitsQuantizer
from transformers import AutoModelForTDT, AutoProcessor

warnings.filterwarnings("ignore")
logging.disable(logging.INFO)  # інакше сотні рядків про кожен вузол графа
src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
processor = AutoProcessor.from_pretrained(src, local_files_only=True)
model = AutoModelForTDT.from_pretrained(src, local_files_only=True, dtype=torch.float32,
                                        attn_implementation="eager").eval()


class Encoder(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.model = model

    def forward(self, features, mask):
        output = self.model.get_audio_features(input_features=features, attention_mask=mask,
                                               output_attention_mask=True)
        return output.pooler_output, output.attention_mask.sum(-1)


class Decoder(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.decoder = model.decoder

    def forward(self, token, h, c):
        output, (h, c) = self.decoder.lstm(self.decoder.embedding(token), (h, c))
        return self.decoder.decoder_projector(output), h, c


class Joint(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.joint = model.joint

    def forward(self, encoder, decoder):
        return self.joint(decoder_hidden_states=decoder, encoder_hidden_states=encoder)


def save(graph, name):
    """Ваги — одним файлом поруч із графом."""
    onnx.save(graph, str(out / f"{name}.onnx"), save_as_external_data=True, all_tensors_to_one_file=True,
              location=f"{name}.onnx.data")


def export(name, module, args, inputs, outputs, axes):
    print(f"Перетворюю: {name}…", flush=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        path = str(Path(tmp) / f"{name}.onnx")
        with torch.inference_mode():
            torch.onnx.export(module.eval(), args, path, input_names=inputs, output_names=outputs,
                              dynamic_axes=axes, opset_version=17, dynamo=False)
        graph = onnx.load(path)
        if name == "encoder":
            # Стискаємо лише ваги: звичайне int8 на довгих записах псує результат.
            quantizer = MatMulNBitsQuantizer(graph, bits=8, block_size=128, is_symmetric=True, accuracy_level=4)
            quantizer.process()
            graph = quantizer.model.model
        (out / f"{name}.onnx.data").unlink(missing_ok=True)
        save(graph, name)


features, mask = torch.randn(1, 1001, 128), torch.ones(1, 1001, dtype=torch.bool)
state = torch.zeros(2, 1, 640)
export("encoder", Encoder(), (features, mask), ["features", "mask"], ["encoded", "length"],
       {"features": {1: "frames"}, "mask": {1: "frames"}, "encoded": {1: "steps"}})
export("decoder", Decoder(), (torch.tensor([[8192]]), state, state), ["token", "h", "c"],
       ["output", "h_out", "c_out"], {})
export("joint", Joint(), (torch.zeros(1, 1, 640), torch.zeros(1, 1, 640)), ["encoder", "decoder"], ["logits"], {})
np.save(out / "mel.npy", processor.feature_extractor.mel_filters.numpy())
if src != out:
    shutil.copy(src / "tokenizer.json", out / "tokenizer.json")
