"""Celoten postopek za C# aplikacijo: ena slika kartice -> JSON na stdout.

    python python\\obdelaj.py "pot\\do\\kartica.jpg" --model modeli\\trocr-arhiv-2

Koraki:
  1. kartica.py: vrsta zadeve, odstranitev črt, razrez na glavo / tabelo / vrstice (binarizirano\\vrstica_XX.jpg)
  2. Tesseract (slv) prebere tipkano glavo (levi del: številke, desni del: naslov)
  3. TrOCR prebere vsako NEPRAZNO vrstico tabele (prazne se preskoči); Tesseract tipkano vrstico prebere še posebej
     (polje "tesseract"), da lahko primerjaš tipkano in ročno pisavo
Na stdout gre samo JSON (UTF-8), vse ostalo na stderr.
"""
import os
from pathlib import Path as _P

KOREN = _P(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(KOREN / "hf_cache"))
os.environ["USE_HUB_KERNELS"] = "NO"

import argparse
import json
import re
import sys
from pathlib import Path

import cv2
from PIL import Image

import kartica
import predobdelava


def tesseract_vrstica(pot, jezik):
    """Tesseract na eni vrstici tabele (za tipkane vrstice, npr. SK 12.3.). Slika je obrezana na besedilo."""
    import numpy as np

    izrez = predobdelava.obrezi_na_besedilo(Image.open(pot).convert("RGB"), rob=12)
    slika = cv2.cvtColor(np.array(izrez), cv2.COLOR_RGB2GRAY)
    return kartica.prepoznaj_tesseract(slika, jezik, psm=7)


def najdi_model():
    """Najnovejši modeli\\trocr-arhiv-N, sicer prednaučeni model."""
    mapa = KOREN / "modeli"
    arhivi = []
    for d in mapa.glob("trocr-arhiv-*"):
        m = re.search(r"(\d+)$", d.name)
        if m and (d / "config.json").exists():
            arhivi.append((int(m.group(1)), d))
    if arhivi:
        return max(arhivi)[1]
    return mapa / "trocr-base-handwritten"


def prepoznaj_vrstice(slike, model_pot, obrezi, device):
    import torch
    from transformers import TrOCRProcessor, VisionEncoderDecoderModel

    processor = TrOCRProcessor.from_pretrained(model_pot, local_files_only=True)
    model = VisionEncoderDecoderModel.from_pretrained(model_pot, local_files_only=True).to(device)
    model.eval()
    vhodi = [predobdelava.obrezi_na_besedilo(s) if obrezi else s.convert("RGB") for s in slike]
    rezultati = []
    for i in range(0, len(vhodi), 8):
        paket = vhodi[i:i + 8]
        pixel = processor(images=paket, return_tensors="pt").pixel_values.to(device)
        with torch.no_grad():
            izhod = model.generate(pixel, max_new_tokens=24)
        rezultati += processor.batch_decode(izhod, skip_special_tokens=True)
    return rezultati


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slika")
    ap.add_argument("--izseki", default=str(KOREN / "rezultati" / "kartice"))
    ap.add_argument("--model", default=None)
    ap.add_argument("--vrstice", type=int, default=6)
    ap.add_argument("--brez-obrezi", action="store_true")
    ap.add_argument("--brez-tesseract", action="store_true")
    ap.add_argument("--jezik", default="slv")
    a = ap.parse_args()

    izhod_json = sys.stdout
    izhod_json.reconfigure(encoding="utf-8")
    sys.stdout = sys.stderr  # vse "print" iz knjižnic gre na stderr

    napake = []
    rez = kartica.obdelaj_kartico(a.slika, a.izseki, a.vrstice, ocr=False)
    mapa = Path(rez["izseki"])

    glava = {"slika": str(mapa / "glava.jpg"), "levo": "", "desno": "", "napaka": ""}
    if not a.brez_tesseract:
        try:
            for ime, kljuc in (("glavaLevo", "levo"), ("glavaDesno", "desno")):
                slika = cv2.imread(str(mapa / f"{ime}.jpg"))
                glava[kljuc] = kartica.prepoznaj_glavo(slika, a.jezik)
        except Exception as e:  # Tesseract ni nameščen / manjka slovenski jezik
            glava["napaka"] = str(e)
            napake.append(f"Tesseract: {e}")

    poti = sorted((mapa / "binarizirano").glob("vrstica_*.jpg"))
    slike = [Image.open(p).convert("RGB") for p in poti]
    prazne = [predobdelava.je_prazna(s) for s in slike]
    aktivne = [i for i, p in enumerate(prazne) if not p]

    tess = {}
    if not a.brez_tesseract:
        for i in aktivne:
            try:
                tess[i] = tesseract_vrstica(poti[i], a.jezik)
            except Exception as e:
                napake.append(f"Tesseract (vrstice): {e}")
                break

    model_pot = Path(a.model) if a.model else najdi_model()
    besedila = {}
    if aktivne:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        prebrano = prepoznaj_vrstice([slike[i] for i in aktivne], model_pot, not a.brez_obrezi, device)
        besedila = dict(zip(aktivne, prebrano))

    vrstice = [
        {"stevilka": i + 1, "slika": str(p), "prazna": prazne[i], "besedilo": besedila.get(i, ""),
         "tesseract": tess.get(i, "")}
        for i, p in enumerate(poti)
    ]
    rezultat = {
        "kartica": rez["kartica"],
        "vrstaZadeve": rez["vrstaZadeve"],
        "izseki": str(mapa),
        "model": model_pot.name,
        "glava": glava,
        "vrstice": vrstice,
        "napake": napake,
    }
    (mapa / "rezultat_aplikacija.json").write_text(json.dumps(rezultat, ensure_ascii=False, indent=2), encoding="utf-8")
    izhod_json.write(json.dumps(rezultat, ensure_ascii=False))
    izhod_json.flush()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
