"""Enkratni prenos prednaučenega modela TrOCR na lokalni disk.

    python python\\prenesi_model.py
Model se shrani v seminarska\\modeli\\trocr-base-handwritten.
Predpomnilnik Hugging Face je v seminarska\\hf_cache (ne v C:\\Users\\...\\.cache),
da se izognemo PermissionError.
"""
import os
from pathlib import Path

KOREN = Path(__file__).resolve().parent.parent
PREDPOMNILNIK = KOREN / "hf_cache"
PREDPOMNILNIK.mkdir(parents=True, exist_ok=True)
# Mora biti nastavljeno PRED uvozom transformers / huggingface_hub.
os.environ["HF_HOME"] = str(PREDPOMNILNIK)
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["USE_HUB_KERNELS"] = "NO"

from transformers import TrOCRProcessor, VisionEncoderDecoderModel  # noqa: E402

IME_MODELA = "microsoft/trocr-base-handwritten"
LOKALNA_MAPA = KOREN / "modeli" / "trocr-base-handwritten"

if __name__ == "__main__":
    LOKALNA_MAPA.mkdir(parents=True, exist_ok=True)
    processor = TrOCRProcessor.from_pretrained(IME_MODELA, cache_dir=PREDPOMNILNIK)
    model = VisionEncoderDecoderModel.from_pretrained(IME_MODELA, cache_dir=PREDPOMNILNIK)
    processor.save_pretrained(LOKALNA_MAPA)
    model.save_pretrained(LOKALNA_MAPA)
    print("Model shranjen v:", LOKALNA_MAPA)
