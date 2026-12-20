"""Fine-tuning TrOCR na lastni učni množici (train) z validacijo po vsaki epohi.

Zagon iz mape seminarska (poti so privzeto relativne na to mapo, cwd ni pomemben):
    python python\\ucenje_trocr.py
    python python\\ucenje_trocr.py --epohe 15 --batch 2 --lr 5e-5 --izhod modeli\\trocr-arhiv-1
Drugo učenje (nadaljevanje z izboljšanim modelom):
    python python\\ucenje_trocr.py --model modeli\\trocr-arhiv-1 --izhod modeli\\trocr-arhiv-2

evidenca.csv (separator ';', UTF-8) ima stolpce: slika (npr. slike\\u00001.png), prepis, skupina.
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

import numpy as np
import pandas as pd
import torch
from jiwer import cer
from PIL import Image
from torch.utils.data import Dataset
from predobdelava import augmentiraj, obrezi_na_besedilo
from transformers import (
    TrainerCallback,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
    TrOCRProcessor,
    VisionEncoderDecoderModel,
)

KOREN = Path(__file__).resolve().parent.parent  # ...\seminarska
MAX_DOLZINA = 64


class ShraniNajboljsi(TrainerCallback):
    """Po vsaki validaciji shrani model, če je boljši (neposredno prek save_pretrained).
    izbira='loss': najnižji eval loss (privzeto); izbira='cer': najnižji eval CER, pri izenačenju eval loss.
    Zamenjava za load_best_model_at_end, ki pri novem transformers ne naloži vseh uteži."""

    def __init__(self, izhod, processor, izbira="loss"):
        self.izhod, self.processor, self.izbira = izhod, processor, izbira
        self.kljuc = (float("inf"), float("inf"))
        self.najboljsi, self.najboljsi_cer, self.epoha = float("inf"), None, None

    def on_evaluate(self, args, state, control, metrics=None, model=None, **kwargs):
        if not metrics or "eval_loss" not in metrics:
            return
        loss, cer_v = metrics["eval_loss"], metrics.get("eval_cer")
        if self.izbira == "cer" and cer_v is not None:
            kljuc = (cer_v, loss)
        else:
            kljuc = (loss, 0.0)
        if kljuc < self.kljuc:
            self.kljuc = kljuc
            self.najboljsi, self.najboljsi_cer, self.epoha = loss, cer_v, state.epoch
            model.save_pretrained(self.izhod)
            self.processor.save_pretrained(self.izhod)
            cer_txt = f", eval CER {cer_v:.4f}" if cer_v is not None else ""
            print(f"  -> novi najboljši model (epoha {state.epoch:.0f}, eval loss {loss:.4f}{cer_txt})")


class UcniPodatki(Dataset):
    def __init__(self, podatki, mapa, processor, obrezi=False, augmentacija=False):
        self.obrezi = obrezi
        self.augmentacija = augmentacija
        self.podatki = podatki.reset_index(drop=True)
        self.mapa = mapa
        self.processor = processor

    def __len__(self):
        return len(self.podatki)

    def __getitem__(self, i):
        vrstica = self.podatki.iloc[i]
        slika = Image.open(self.mapa / vrstica["slika"]).convert("RGB")
        if self.obrezi:
            slika = obrezi_na_besedilo(slika)
        if self.augmentacija:
            slika = augmentiraj(slika)
        pixel_values = self.processor(images=slika, return_tensors="pt").pixel_values.squeeze(0)
        oznake = self.processor.tokenizer(
            str(vrstica["prepis"]),
            padding="max_length",
            max_length=MAX_DOLZINA,
            truncation=True,
            return_tensors="pt",
        ).input_ids.squeeze(0)
        oznake[oznake == self.processor.tokenizer.pad_token_id] = -100
        return {"pixel_values": pixel_values, "labels": oznake}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapa", default=str(KOREN / "ucenje"))
    ap.add_argument("--model", default=str(KOREN / "modeli" / "trocr-base-handwritten"))
    ap.add_argument("--izhod", default=None,
                    help="mapa novega modela (privzeto: naslednji prosti modeli\\trocr-arhiv-N)")
    ap.add_argument("--epohe", type=int, default=10)
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--obrezi", action="store_true",
                    help="pred učenjem obreži izrez na besedilo (isto uporabi pri testu!)")
    ap.add_argument("--augmentacija", action="store_true",
                    help="naključne spremembe učnih slik (velikost, nagib, kontrast ...)")
    ap.add_argument("--samo-preverjeno", action="store_true",
                    help="uporabi samo zapise s statusom 'preverjeno'")
    ap.add_argument("--izbira", choices=["loss", "cer"], default="loss",
                    help="po čem izbere najboljšo epoho na validacijski skupini (privzeto eval loss)")
    a = ap.parse_args()

    if a.izhod is None:
        # naslednja številka: največji N med modeli in zapisi o učenju + 1 (nikoli ne prepiše obstoječega)
        import re
        najvecji = 0
        obstojeci = list((KOREN / "modeli").glob("trocr-arhiv-*")) + \
            list((KOREN / "rezultati" / "ucenje").glob("trocr-arhiv-*.json"))
        for p in obstojeci:
            m = re.match(r"trocr-arhiv-(\d+)", p.name)
            if m:
                najvecji = max(najvecji, int(m.group(1)))
        a.izhod = str(KOREN / "modeli" / f"trocr-arhiv-{najvecji + 1}")
    elif (Path(a.izhod) / "config.json").exists():
        raise SystemExit(f"Model {a.izhod} že obstaja. Izberi drugo ime (--izhod), da ga ne prepišeš.")
    print("Novi model:", a.izhod)

    mapa = Path(a.mapa)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print("Naprava:", device)

    processor = TrOCRProcessor.from_pretrained(a.model, local_files_only=True)
    model = VisionEncoderDecoderModel.from_pretrained(a.model, local_files_only=True)
    model.config.decoder_start_token_id = processor.tokenizer.cls_token_id
    model.config.pad_token_id = processor.tokenizer.pad_token_id
    model.config.eos_token_id = processor.tokenizer.sep_token_id
    model.config.vocab_size = model.config.decoder.vocab_size
    # Nastavitve generiranja gredo v generation_config (novejši transformers config ne dovoli več).
    gc = model.generation_config
    gc.max_length = MAX_DOLZINA
    gc.num_beams = 4
    gc.decoder_start_token_id = processor.tokenizer.cls_token_id
    gc.pad_token_id = processor.tokenizer.pad_token_id
    gc.eos_token_id = processor.tokenizer.sep_token_id
    gc.early_stopping = True

    # utf-8-sig: CsvHelper zapiše BOM
    podatki = pd.read_csv(mapa / "evidenca.csv", encoding="utf-8-sig", sep=";", keep_default_na=False)
    podatki = podatki[(podatki["slika"] != "") & (podatki["prepis"] != "")]
    if a.samo_preverjeno:
        podatki = podatki[podatki["status"] == "preverjeno"]

    ucni = UcniPodatki(podatki[podatki["skupina"] == "train"], mapa, processor, a.obrezi, a.augmentacija)
    valid = UcniPodatki(podatki[podatki["skupina"] == "validation"], mapa, processor, a.obrezi)
    print(f"Učnih: {len(ucni)}, validacijskih: {len(valid)}")
    if len(ucni) == 0 or len(valid) == 0:
        raise SystemExit("Potrebuješ vsaj nekaj zapisov v skupinah train in validation.")

    def metrike(pred):
        ids = np.where(pred.predictions < 0, processor.tokenizer.pad_token_id, pred.predictions)
        lab = np.where(pred.label_ids < 0, processor.tokenizer.pad_token_id, pred.label_ids)
        besedila = processor.batch_decode(ids, skip_special_tokens=True)
        pravilno = processor.batch_decode(lab, skip_special_tokens=True)
        return {"cer": cer(pravilno, besedila)}

    nastavitve = Seq2SeqTrainingArguments(
        output_dir=str(KOREN / "rezultati" / "ucenje" / "_trainer"),
        num_train_epochs=a.epohe,
        per_device_train_batch_size=a.batch,
        per_device_eval_batch_size=a.batch,
        learning_rate=a.lr,
        eval_strategy="epoch",
        save_strategy="no",
        logging_strategy="epoch",
        predict_with_generate=True,
        bf16=torch.cuda.is_available() and torch.cuda.is_bf16_supported(),
        fp16=torch.cuda.is_available() and not torch.cuda.is_bf16_supported(),
        report_to="none",
    )

    najboljsi = ShraniNajboljsi(a.izhod, processor, a.izbira)
    trener = Seq2SeqTrainer(
        model=model,
        args=nastavitve,
        train_dataset=ucni,
        eval_dataset=valid,
        processing_class=processor,
        compute_metrics=metrike,
        callbacks=[najboljsi],
    )
    trener.train()

    print("\nPoteka učenja (iščeš epoho, kjer eval loss neha padati):")
    for zapis in trener.state.log_history:
        if "loss" in zapis:
            print(f"Epoha {zapis['epoch']:.0f} | train loss {zapis['loss']:.4f}")
        if "eval_loss" in zapis:
            print(f"Epoha {zapis['epoch']:.0f} | eval loss  {zapis['eval_loss']:.4f} | eval CER {zapis.get('eval_cer', float('nan')):.3f}")

    cer_txt = f", eval CER {najboljsi.najboljsi_cer:.4f}" if najboljsi.najboljsi_cer is not None else ""
    print(f"Najboljši model (izbira po {a.izbira}: epoha {najboljsi.epoha:.0f}, eval loss {najboljsi.najboljsi:.4f}{cer_txt}) je v: {a.izhod}")

    # zgodovina učenja za dokumentacijo (graf train/eval loss): rezultati\ucenje\<ime modela>.json
    epohe = {}
    for zapis in trener.state.log_history:
        e = round(zapis["epoch"]) if "epoch" in zapis else None
        if e is None:
            continue
        if "loss" in zapis:
            epohe.setdefault(e, {"epoha": e})["train_loss"] = zapis["loss"]
        if "eval_loss" in zapis:
            epohe.setdefault(e, {"epoha": e})["eval_loss"] = zapis["eval_loss"]
            epohe[e]["eval_cer"] = zapis.get("eval_cer")
    poroclo = {
        "model": Path(a.izhod).name,
        "zacetni_model": Path(a.model).name,
        "epohe": a.epohe, "batch": a.batch, "lr": a.lr,
        "obrezi": a.obrezi, "augmentacija": a.augmentacija, "samo_preverjeno": a.samo_preverjeno,
        "najboljsa_epoha": int(najboljsi.epoha) if najboljsi.epoha is not None else None,
        "izbira_epohe": a.izbira,
        "najboljsi_eval_loss": najboljsi.najboljsi,
        "najboljsi_eval_cer": najboljsi.najboljsi_cer,
        "potek": [epohe[k] for k in sorted(epohe)],
    }
    izhod_json = KOREN / "rezultati" / "ucenje" / f"{Path(a.izhod).name}.json"
    izhod_json.parent.mkdir(parents=True, exist_ok=True)
    izhod_json.write_text(json.dumps(poroclo, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Zgodovina učenja:", izhod_json)


if __name__ == "__main__":
    main()
