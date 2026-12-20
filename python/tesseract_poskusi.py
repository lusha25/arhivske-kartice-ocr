"""Vrednotenje Tesseracta na tipkanem besedilu (glava kartice) z različnimi predobdelavami in nastavitvami.

1) Priprava referenčnih prepisov (enkrat). Program razreže kartice, prebere glavo s privzetimi nastavitvami
   in zapiše predlog v referenca\\tipkano.csv. Predlog POPRAVI ročno, da je prepis natanko tak kot na kartici:
    python python\\tesseract_poskusi.py --pripravi --karte "D:\\Arhiv NG\\testne_kartice"

2) Poskusi (vse kombinacije predobdelave, povečave in načina strani) + CER/WER glede na referenco:
    python python\\tesseract_poskusi.py --karte "D:\\Arhiv NG\\testne_kartice"
   Rezultat: razpredelnica v konzoli + rezultati\\tesseract\\tesseract_poskusi.json

Referenca ima stolpce kartica;polje;besedilo (polje = glavaLevo ali glavaDesno), ločilo ;, UTF-8.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import cv2

import kartica

KOREN = Path(__file__).resolve().parent.parent
REFERENCA = KOREN / "referenca" / "tipkano.csv"
POLJA = ("glavaLevo", "glavaDesno")
PRIPONE = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}

PREDOBDELAVE = ["siva", "prag150", "prag200", "otsu", "adaptivno"]
POVECAVE = [1, 2]
NACINI_STRANI = [4, 6, 11]


# ---------- predobdelava ----------

def predobdelaj(slika, nacin, povecava):
    siva = cv2.cvtColor(slika, cv2.COLOR_BGR2GRAY) if slika.ndim == 3 else slika
    if povecava != 1:
        siva = cv2.resize(siva, None, fx=povecava, fy=povecava, interpolation=cv2.INTER_CUBIC)
    if nacin == "siva":
        return siva
    if nacin == "prag150":
        return cv2.threshold(siva, 150, 255, cv2.THRESH_BINARY)[1]
    if nacin == "prag200":
        return cv2.threshold(siva, 200, 255, cv2.THRESH_BINARY)[1]
    if nacin == "otsu":
        return cv2.threshold(siva, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    if nacin == "adaptivno":
        blok = 31 if povecava == 1 else 61
        return cv2.adaptiveThreshold(siva, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, blok, 10)
    raise ValueError(nacin)


def preberi(slika, jezik, psm):
    return kartica.prepoznaj_tesseract(slika, jezik, psm=psm)


# ---------- metrike (brez zunanjih knjižnic) ----------

def razdalja(a, b):
    """Levenshteinova razdalja med dvema zaporedjema (nizoma znakov ali seznamoma besed)."""
    prej = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        trenutna = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cena = 0 if a[i - 1] == b[j - 1] else 1
            trenutna[j] = min(prej[j] + 1, trenutna[j - 1] + 1, prej[j - 1] + cena)
        prej = trenutna
    return prej[-1]


def normaliziraj(besedilo):
    return " ".join(besedilo.split())


def cer_wer(pravilno, prepoznano):
    """CER in WER za seznam parov; napake se seštejejo, delijo se s skupno dolžino reference."""
    napake_znakov = napake_besed = znakov = besed = 0
    for p, q in zip(pravilno, prepoznano):
        napake_znakov += razdalja(p, q)
        znakov += len(p)
        napake_besed += razdalja(p.split(), q.split())
        besed += len(p.split())
    return napake_znakov / max(znakov, 1), napake_besed / max(besed, 1)


# ---------- priprava ----------

def poisci_kartice(mapa):
    return sorted(p for p in Path(mapa).iterdir() if p.suffix.lower() in PRIPONE)


def razrezi(karte, izseki, stevilo_vrstic):
    """Razreže kartice (brez OCR), da obstajajo izrezi glavaLevo/glavaDesno. Vrne {ime kartice: mapa izsekov}."""
    mape = {}
    for pot in karte:
        rez = kartica.obdelaj_kartico(pot, str(izseki), stevilo_vrstic, ocr=False)
        mape[pot.stem] = Path(rez["izseki"])
    return mape


def beri_referenco():
    if not REFERENCA.exists():
        return []
    with open(REFERENCA, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def pripravi(a):
    izseki = Path(a.izseki)
    karte = poisci_kartice(a.karte)
    if not karte:
        raise SystemExit(f"V mapi {a.karte} ni slik kartic.")
    mape = razrezi(karte, izseki, a.vrstice)
    obstojece = {(r["kartica"], r["polje"]) for r in beri_referenco()}
    nove = []
    for ime, mapa in mape.items():
        for polje in POLJA:
            if (ime, polje) in obstojece:
                continue
            slika = cv2.imread(str(mapa / f"{polje}.jpg"))
            try:
                predlog = normaliziraj(preberi(predobdelaj(slika, "adaptivno", 1), a.jezik, 6))
            except Exception as e:  # Tesseract ni nameščen / manjka jezik
                print("Tesseract:", e, file=sys.stderr)
                predlog = ""
            nove.append({"kartica": ime, "polje": polje, "besedilo": predlog})
    REFERENCA.parent.mkdir(parents=True, exist_ok=True)
    nov_dokument = not REFERENCA.exists()
    with open(REFERENCA, "a", encoding="utf-8-sig" if nov_dokument else "utf-8", newline="") as f:
        pisalec = csv.DictWriter(f, fieldnames=["kartica", "polje", "besedilo"], delimiter=";")
        if nov_dokument:
            pisalec.writeheader()
        pisalec.writerows(nove)
    print(f"Dodanih {len(nove)} vrstic v {REFERENCA}")
    print("Odpri datoteko in popravi stolpec »besedilo«, da bo natanko tak kot na kartici.")


# ---------- poskusi ----------

def poskusi(a):
    reference = [r for r in beri_referenco() if normaliziraj(r["besedilo"]) != ""]
    if not reference:
        raise SystemExit(f"Ni referenčnih prepisov v {REFERENCA}. Najprej zaženi z --pripravi in popravi prepise.")
    karte = {p.stem: p for p in poisci_kartice(a.karte)}
    izseki = Path(a.izseki)
    mape = razrezi([karte[k] for k in sorted({r["kartica"] for r in reference}) if k in karte], izseki, a.vrstice)

    izrezi = []
    for r in reference:
        mapa = mape.get(r["kartica"])
        if mapa is None:
            print("Preskočeno (kartice ni v mapi):", r["kartica"])
            continue
        slika = cv2.imread(str(mapa / f"{r['polje']}.jpg"))
        izrezi.append((slika, normaliziraj(r["besedilo"]), r["polje"]))

    rezultati = []
    for nacin in PREDOBDELAVE:
        for povecava in POVECAVE:
            for psm in NACINI_STRANI:
                pravilno, prepoznano = [], []
                for slika, ref, _polje in izrezi:
                    try:
                        besedilo = normaliziraj(preberi(predobdelaj(slika, nacin, povecava), a.jezik, psm))
                    except Exception as e:
                        raise SystemExit(f"Tesseract ne deluje: {e}")
                    pravilno.append(ref)
                    prepoznano.append(besedilo)
                cer, wer = cer_wer(pravilno, prepoznano)
                rezultati.append({"predobdelava": nacin, "povecava": povecava, "psm": psm,
                                  "CER": round(cer, 4), "WER": round(wer, 4), "izrezov": len(izrezi)})
                print(f"{nacin:10} x{povecava}  psm {psm:2}   CER {cer:.3f}   WER {wer:.3f}")

    rezultati.sort(key=lambda r: (r["CER"], r["WER"]))
    print("\nNajboljših 5 nastavitev:")
    for r in rezultati[:5]:
        print(f"  {r['predobdelava']:10} x{r['povecava']}  psm {r['psm']:2}   CER {r['CER']:.3f}   WER {r['WER']:.3f}")

    # Razčlenitev najboljše nastavitve po poljih (levo = številka kartice, desno = naslov)
    naj = rezultati[0]
    print(f"\nNajboljša nastavitev ({naj['predobdelava']} x{naj['povecava']} psm {naj['psm']}) po poljih:")
    for polje in POLJA:
        deli = [(s, r) for s, r, p in izrezi if p == polje]
        if not deli:
            continue
        pravilno = [r for _, r in deli]
        prepoznano = [normaliziraj(preberi(predobdelaj(s, naj["predobdelava"], naj["povecava"]), a.jezik, naj["psm"]))
                      for s, _ in deli]
        cer, wer = cer_wer(pravilno, prepoznano)
        print(f"  {polje:11} izrezov {len(deli):2}   CER {cer:.3f}   WER {wer:.3f}")
        for r, p in zip(pravilno, prepoznano):
            print(f"     ref: {r}\n     tes: {p}")

    izhod = KOREN / "rezultati" / "tesseract" / "tesseract_poskusi.json"
    izhod.parent.mkdir(parents=True, exist_ok=True)
    izhod.write_text(json.dumps(rezultati, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Shranjeno:", izhod)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--karte", required=True, help="mapa s slikami celih kartic")
    ap.add_argument("--izseki", default=str(KOREN / "rezultati" / "tesseract" / "izrezi"))
    ap.add_argument("--vrstice", type=int, default=6)
    ap.add_argument("--jezik", default="slv")
    ap.add_argument("--pripravi", action="store_true", help="samo pripravi predlog referenčnih prepisov")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    pripravi(a) if a.pripravi else poskusi(a)


if __name__ == "__main__":
    main()
