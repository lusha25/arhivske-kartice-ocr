"""Zbere vse rezultate iz mape rezultati v eno preglednico (rezultati\\povzetek.md) za dokumentacijo.

    python python\\povzetek.py

Prebere:
  rezultati\\trocr\\*.json                  CER/WER modelov TrOCR (test_trocr.py)
  rezultati\\tesseract\\tesseract_poskusi.json  poskusi s Tesseractom (tesseract_poskusi.py)
  rezultati\\ucenje\\*.json                 potek učenja (ucenje_trocr.py)
"""
import json
from pathlib import Path

KOREN = Path(__file__).resolve().parent.parent
R = KOREN / "rezultati"


def tabela(glava, vrstice):
    if not vrstice:
        return "(ni podatkov)\n"
    t = "| " + " | ".join(glava) + " |\n| " + " | ".join("---" for _ in glava) + " |\n"
    for v in vrstice:
        t += "| " + " | ".join(str(x) for x in v) + " |\n"
    return t


def main():
    izhod = ["# Povzetek rezultatov\n"]

    # TrOCR
    vrstice = []
    for pot in sorted((R / "trocr").glob("*.json")):
        try:
            podatki = json.loads(pot.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for model, r in podatki.items():
            if not isinstance(r, dict) or "CER" not in r:
                continue
            obrezi = "da" if r.get("obrezi") else ("ne" if "obrezi" in r else "?")
            vrstice.append([pot.name, Path(model.rstrip("\\/")).name, r.get("skupina", "?"), obrezi,
                            f"{r['CER']:.3f}", f"{r['WER']:.3f}", r.get("stevilo_primerov", "?"),
                            len(r.get("napacni_primeri", []))])
    izhod.append("## TrOCR (rokopis): CER in WER na izbrani skupini\n")
    izhod.append(tabela(["datoteka", "model", "skupina", "obrezi", "CER", "WER", "primerov", "napačnih"], vrstice))

    # Tesseract
    pot = R / "tesseract" / "tesseract_poskusi.json"
    izhod.append("\n## Tesseract (tipkano besedilo): najboljše in najslabše nastavitve\n")
    if pot.exists():
        r = json.loads(pot.read_text(encoding="utf-8"))
        izbor = r[:5] + r[-3:] if len(r) > 8 else r
        izhod.append(tabela(["predobdelava", "povečava", "psm", "CER", "WER", "izrezov"],
                            [[x["predobdelava"], x["povecava"], x["psm"], x["CER"], x["WER"], x["izrezov"]] for x in izbor]))
    else:
        izhod.append("(ni podatkov)\n")

    # učenje
    vrstice = []
    for pot in sorted((R / "ucenje").glob("*.json")):
        u = json.loads(pot.read_text(encoding="utf-8"))
        vrstice.append([u["model"], u["zacetni_model"], u["epohe"], u["batch"], u["lr"],
                        "da" if u["obrezi"] else "ne", "da" if u["augmentacija"] else "ne",
                        u["najboljsa_epoha"], f"{u['najboljsi_eval_loss']:.4f}"])
    izhod.append("\n## Učenje modelov\n")
    izhod.append(tabela(["model", "začetni", "epohe", "batch", "lr", "obrezi", "augmentacija",
                         "najboljša epoha", "eval loss"], vrstice))

    R.mkdir(parents=True, exist_ok=True)
    (R / "povzetek.md").write_text("\n".join(izhod), encoding="utf-8")
    print("Shranjeno:", R / "povzetek.md")


if __name__ == "__main__":
    main()
