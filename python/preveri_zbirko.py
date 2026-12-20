"""Preveri učno zbirko: obstoj slik, prepise, razdelitev po skupinah in po karticah.

    python python\\preveri_zbirko.py
    python python\\preveri_zbirko.py --mapa D:\\Arhiv NG\\ucenje
"""
import argparse
import re
import sys
from pathlib import Path

import pandas as pd

KOREN = Path(__file__).resolve().parent.parent


def preveri(a):
    mapa = Path(a.mapa)

    d = pd.read_csv(mapa / "evidenca.csv", encoding="utf-8-sig", sep=";", keep_default_na=False)
    print(f"Vseh zapisov v evidenci: {len(d)}")
    z = d[(d["slika"] != "") & (d["prepis"] != "") & d["skupina"].isin(["train", "validation", "test"])].copy()
    print(f"Uporabnih zapisov (slika + prepis + skupina): {len(z)}\n")

    print("Zapisov po skupinah:")
    for sk in ("train", "validation", "test"):
        print(f"  {sk:11} {len(z[z.skupina == sk]):3}   kartic: {z[z.skupina == sk].kartica.nunique()}")

    # 1. slike obstajajo
    manjka = [s for s in z["slika"] if not (mapa / s).exists()]
    print(f"\nManjkajoče slike: {len(manjka)}")
    for s in manjka[:10]:
        print("  ", s)

    # 2. ista kartica v več skupinah = uhajanje podatkov
    po_kartici = z.groupby("kartica")["skupina"].nunique()
    mesane = po_kartici[po_kartici > 1]
    print(f"Kartice v več skupinah (NE sme biti): {len(mesane)}")
    for k in mesane.index:
        print("  ", k, sorted(z[z.kartica == k].skupina.unique()))

    # 3. dvomljivi prepisi
    print("\nDvomljivi prepisi (preglej ročno):")
    n = 0
    for _, r in z.iterrows():
        p = str(r["prepis"])
        opombe = []
        if re.search(r"\s/|/\s", p):
            opombe.append("presledek ob poševnici")
        if p != p.strip() or "  " in p:
            opombe.append("odvečni presledek")
        if r["status"] != "preverjeno":
            opombe.append("nepreverjeno")
        if opombe:
            n += 1
            print(f"  {r['slika']:22} {p!r:16} {', '.join(opombe)}")
    print(f"  ({n} zapisov)")

    # 4. podvojeni ID/slike
    dup = z[z.duplicated("slika", keep=False)]
    print(f"\nPodvojene slike: {len(dup)}")

    # 5. porazdelitev prepisov
    print("\nVrste prepisov: " + ", ".join(f"{k}={v}" for k, v in {
        "SK": z.prepis.str.upper().str.startswith("SK").sum(),
        "aa": z.prepis.str.lower().str.startswith("aa").sum(),
        "Reš": z.prepis.str.startswith("Reš").sum(),
        "letnica": z.prepis.str.fullmatch(r"\d{4}").sum(),
        "drugo": 0,
    }.items() if k != "drugo"))

    if len(z[z.skupina == "test"]) < 20 or len(z[z.skupina == "validation"]) < 10:
        print("\nOPOZORILO: testna (<20) ali validacijska (<10) skupina je zelo majhna – CER/WER bosta zelo nezanesljiva.")


    if a.ustvari_csv:
        for sk in ("train", "validation", "test"):
            d[d.skupina == sk].to_csv(mapa / f"{sk}.csv", sep=";", index=False, encoding="utf-8-sig")
        print("\nZapisano: train.csv, validation.csv, test.csv (v mapi ucenje)")


class Tee:
    """Izpis gre na zaslon in hkrati v pomnilnik, da ga lahko shranimo v rezultati\\zbirka."""

    def __init__(self, tok):
        self.tok, self.zbrano = tok, []

    def write(self, besedilo):
        self.zbrano.append(besedilo)
        return self.tok.write(besedilo)

    def flush(self):
        self.tok.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapa", default=str(KOREN / "ucenje"))
    ap.add_argument("--ustvari-csv", action="store_true",
                    help="zapiše tudi train.csv, validation.csv in test.csv (kot v navodilih)")
    a = ap.parse_args()

    zaslon = sys.stdout
    tee = Tee(zaslon)
    sys.stdout = tee
    try:
        preveri(a)
    finally:
        sys.stdout = zaslon
    izhod = KOREN / "rezultati" / "zbirka" / "preverjanje_zbirke.txt"
    izhod.parent.mkdir(parents=True, exist_ok=True)
    izhod.write_text("".join(tee.zbrano), encoding="utf-8")
    print("\nPoročilo shranjeno:", izhod)


if __name__ == "__main__":
    main()
