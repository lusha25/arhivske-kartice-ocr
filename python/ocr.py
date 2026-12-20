
import sys
import json
import cv2
import pytesseract
from pytesseract import Output
from pathlib import Path


# Pot do Tesseracta, če ni v sistemski poti
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

def doloci_vrsto_zadeve(slika):
    visina, sirina = slika.shape[:2]

    # Pregledujemo pas med y = 10 in y = 20.
    # Prvih 10 pikslov po osi x izpustimo.
    y1 = 5
    y2 = min(21, visina)
    x1 = 10
    x2 = sirina - 10

    if y2 <= y1 or x2 <= x1:
        return "osebna zadeva"

    pas = slika[y1:y2, x1:x2]

    # 1. Iskanje zelene oznake na barvni sliki.
    hsv = cv2.cvtColor(pas, cv2.COLOR_BGR2HSV)

    zelena = cv2.inRange(
        hsv,
        (35, 50, 30),
        (90, 255, 255)
    )

    # Preverimo, ali je v vsaj eni vrstici dovolj zelene barve.
    for vrstica in zelena:
        if cv2.countNonZero(vrstica) >= 15:
            return "stvarna zadeva"

    # 2. Iskanje črne oznake.
    # Deluje tudi, če je slika že črno-bela.
    sivine = cv2.cvtColor(pas, cv2.COLOR_BGR2GRAY)

    crna = cv2.inRange(sivine, 0, 80)

    for vrstica in crna:
        if cv2.countNonZero(vrstica) >= 15:
            return "stvarna zadeva"

    return "osebna zadeva"
def prepoznaj_sliko(vhodna_pot, izhodna_pot):
    original = cv2.imread(str(vhodna_pot))

    if original is None:
        raise FileNotFoundError(
            f"Slike ni mogoče odpreti: {vhodna_pot}"
        )
    vrsta_zadeve = doloci_vrsto_zadeve(original)
    prikaz = original.copy()

    gray = cv2.cvtColor(
        original,
        cv2.COLOR_BGR2GRAY
    )

    _, binary = cv2.threshold(
        gray,
        200,
        255,
        cv2.THRESH_BINARY
    )

    podatki = pytesseract.image_to_data(
        binary,
        lang="slv",
        config="--oem 3 --psm 6",
        output_type=Output.DICT
    )

    prepoznane_besede = []

    for i, tekst in enumerate(podatki["text"]):
        tekst = tekst.strip()

        if not tekst:
            continue

        try:
            zanesljivost = float(podatki["conf"][i])
        except (ValueError, TypeError):
            continue

        if zanesljivost < 0:
            continue

        x = podatki["left"][i]
        y = podatki["top"][i]
        sirina = podatki["width"][i]
        visina = podatki["height"][i]

        cv2.rectangle(
            prikaz,
            (x, y),
            (x + sirina, y + visina),
            (0, 0, 255),
            2
        )

        prepoznane_besede.append({
            "tekst": tekst,
            "x": x,
            "y": y,
            "sirina": sirina,
            "visina": visina,
            "zanesljivost": zanesljivost
        })

    uspeh = cv2.imwrite(str(izhodna_pot), prikaz)

    if not uspeh:
        raise IOError(
            f"Rezultata ni mogoče shraniti: {izhodna_pot}"
        )

    # Podatki, ki jih vrnemo C# aplikaciji
    rezultat = {
    "besedilo": " ".join(
        beseda["tekst"] for beseda in prepoznane_besede
    ),
    "steviloBesed": len(prepoznane_besede),
    "izhodnaSlika": str(izhodna_pot),
    "vrstaZadeve": vrsta_zadeve,
    "besede": prepoznane_besede
    }

    return rezultat


def main():
    sys.stdout.reconfigure(encoding="utf-8") #potrebno dodati za prepoznavanje vseh znakov
    sys.stderr.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        raise ValueError(
            "Uporaba: python ocr.py vhodna_slika izhodna_slika"
        )

    vhodna_pot = Path(sys.argv[1])
    izhodna_pot = Path(sys.argv[2])

    rezultat = prepoznaj_sliko(vhodna_pot, izhodna_pot)

    # Standardni izhod vsebuje samo JSON.
    print(json.dumps(rezultat, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as napaka:
        print(str(napaka), file=sys.stderr)
        sys.exit(1)
