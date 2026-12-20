"""Prepoznava rokopisa za C# aplikacijo: slike izrezov -> JSON na stdout.

Uporaba:
    python trocr_predict.py modeli/trocr-arhiv-1 izrez1.png izrez2.png ...
"""
import os
from pathlib import Path as _P

# Predpomnilnik Hugging Face v projektu (privzeta mapa v C:\\Users\\...\\.cache je pri tebi zaklenjena).
os.environ.setdefault("HF_HOME", str(_P(__file__).resolve().parent.parent / "hf_cache"))
# Izklop prenosa optimiziranih jeder z interneta (povzroča 429 napake in ni potreben).
os.environ["USE_HUB_KERNELS"] = "NO"
import json
import sys

import torch
from PIL import Image
from predobdelava import obrezi_na_besedilo
from transformers import TrOCRProcessor, VisionEncoderDecoderModel


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3:
        raise ValueError("Uporaba: python trocr_predict.py model slika [slika ...]")
    obrezi = "--obrezi" in sys.argv
    argumenti = [x for x in sys.argv[1:] if x != "--obrezi"]
    model_pot, slike = argumenti[0], argumenti[1:]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    processor = TrOCRProcessor.from_pretrained(model_pot, local_files_only=True)
    model = VisionEncoderDecoderModel.from_pretrained(model_pot, local_files_only=True).to(device)
    model.eval()

    rezultat = []
    for pot in slike:
        slika = Image.open(pot).convert("RGB")
        if obrezi:
            slika = obrezi_na_besedilo(slika)
        vhod = processor(images=slika, return_tensors="pt").pixel_values.to(device)
        with torch.no_grad():
            izhod = model.generate(vhod, max_new_tokens=24)
        rezultat.append({
            "slika": pot,
            "besedilo": processor.batch_decode(izhod, skip_special_tokens=True)[0],
        })
    print(json.dumps(rezultat, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
