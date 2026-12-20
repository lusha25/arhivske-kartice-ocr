"""Vrednotenje modelov (CER, WER) na testni (ali validacijski) skupini + analiza napak.

Primerjava pred in po učenju:
    python python\\test_trocr.py --modeli modeli\\trocr-base-handwritten modeli\\trocr-arhiv-1
Vse označene vrstice (smiselno SAMO za model, ki se ni učil, tj. prednaučeni):
    python python\\test_trocr.py --skupina vse --modeli modeli\\trocr-base-handwritten
Validacijska skupina namesto testne:
    python python\\test_trocr.py --skupina validation --modeli modeli\\trocr-arhiv-1
Rezultat: izpis v konzoli + rezultati\\trocr\\vrednotenje_<skupina>.json
"""
import os
from pathlib import Path as _P

# Predpomnilnik Hugging Face v projektu (privzeta mapa v C:\\Users\\...\\.cache je pri tebi zaklenjena).
os.environ.setdefault("HF_HOME", str(_P(__file__).resolve().parent.parent / "hf_cache"))
# Izklop prenosa optimiziranih jeder z interneta (povzroča 429 napake in ni potreben).
os.environ["USE_HUB_KERNELS"] = "NO"
import argparse
import json
from pathlib import Path

import pandas as pd
import torch
from jiwer import cer, wer
from PIL import Image
from predobdelava import obrezi_na_besedilo
from transformers import TrOCRProcessor, VisionEncoderDecoderModel

KOREN = Path(__file__).resolve().parent.parent


def prepoznaj(model_pot, slike, device, obrezi=False):
    processor = TrOCRProcessor.from_pretrained(model_pot, local_files_only=True)
    model = VisionEncoderDecoderModel.from_pretrained(model_pot, local_files_only=True).to(device)
    model.eval()
    rezultati = []
    for pot in slike:
        slika = Image.open(pot).convert("RGB")
        if obrezi:
            slika = obrezi_na_besedilo(slika)
        vhod = processor(images=slika, return_tensors="pt").pixel_values.to(device)
        with torch.no_grad():
            izhod = model.generate(vhod, max_new_tokens=24)
        rezultati.append(processor.batch_decode(izhod, skip_special_tokens=True)[0])
    return rezultati


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapa", default=str(KOREN / "ucenje"))
    ap.add_argument("--modeli", nargs="+", required=True)
    ap.add_argument("--skupina", default="test", choices=["test", "validation", "train", "vse"])
    ap.add_argument("--izhod", default=None)
    ap.add_argument("--obrezi", action="store_true", help="obreži izrez na besedilo (mora ustrezati učenju)")
    a = ap.parse_args()

    mapa = Path(a.mapa)
    izhodna = Path(a.izhod) if a.izhod else KOREN / "rezultati" / "trocr" / f"vrednotenje_{a.skupina}{'_obrezi' if a.obrezi else ''}.json"
    device = "cuda" if torch.cuda.is_available() else "cpu"

    podatki = pd.read_csv(mapa / "evidenca.csv", encoding="utf-8-sig", sep=";", keep_default_na=False)
    sk = podatki[(podatki["prepis"] != "") & (podatki["slika"] != "")
                 & podatki["skupina"].isin(["train", "validation", "test"])]
    if a.skupina != "vse":
        sk = sk[sk["skupina"] == a.skupina]
    if len(sk) == 0:
        raise SystemExit(f"V evidenci ni zapisov skupine '{a.skupina}'.")
    slike = [mapa / s for s in sk["slika"]]
    pravilno = [str(p) for p in sk["prepis"]]

    izhod = {}
    for model_pot in a.modeli:
        pred = prepoznaj(model_pot, slike, device, a.obrezi)
        napake = [
            {"slika": s, "pravilno": p, "prepoznano": q}
            for s, p, q in zip(sk["slika"], pravilno, pred)
            if p != q
        ]
        izhod[model_pot] = {
            "skupina": a.skupina,
            "obrezi": a.obrezi,
            "CER": cer(pravilno, pred),
            "WER": wer(pravilno, pred),
            "stevilo_primerov": len(pravilno),
            "napacni_primeri": napake,
        }
        print(f"{model_pot}\n  CER={izhod[model_pot]['CER']:.3f}  WER={izhod[model_pot]['WER']:.3f}  "
              f"({len(napake)}/{len(pravilno)} napačnih)")
        for s_, p, q in zip(sk["slika"], pravilno, pred):
            print(f"    Pravilno: {p!r:22} Prepoznano: {q!r:22} {'pravilno' if p == q else 'napaka'}")

    izhodna.parent.mkdir(parents=True, exist_ok=True)
    izhodna.write_text(json.dumps(izhod, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Shranjeno:", izhodna)


if __name__ == "__main__":
    main()
