"""Obdelava arhivske kartice po gradivu: vrsta zadeve -> odstranjevanje črt ->
rezanje (glava, tabela, vrstice) -> binarizacija -> Tesseract -> JSON.

Uporaba:
    python python\\kartica.py pot\\do\\021.05.jpg
    python python\\kartica.py pot\\do\\021.05.jpg --vrstice 6
Izseki (glava.jpg, glavaLevo.jpg, glavaDesno.jpg, tabela.jpg, vrstice\\vrstica_01.png,
binarizirano\\vrstica_01.jpg ...)
se shranijo v <izseki>\\<ime kartice>\\ — ta struktura se ujema z WPF aplikacijo za
označevanje (išče podmape 'vrstice').
Rezultat (JSON) gre na stdout in v <izseki>\\<ime kartice>\\rezultat.json.

Vsi parametri so na vrhu datoteke, da jih lahko spreminjaš in primerjaš vpliv.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

# ---- Parametri (vpliv opiši v dokumentaciji) ---------------------------------
ZELENA_SPODNJA = (35, 70, 50)      # HSV območje zelenih črt/oznake
ZELENA_ZGORNJA = (85, 255, 255)
PRAG_BINARIZACIJE = 200            # metoda "binary"
ADAPTIVNI_BLOK = 31                # adaptivni threshold: velikost soseščine (liho)
ADAPTIVNI_C = 10                   # adaptivni threshold: odštevanje
JEDRO_VODORAVNO_DELEZ = 30         # dolžina jedra = širina // to število
PRAG_DELEZA = 0.3                  # črta mora pokriti vsaj ta delež širine
GLAVA_DELITEV = 0.25               # levi del glave (številke) / desni del (naslov), delež širine
GLAVA_DELEZ = 0.55                 # privzeta meja glava/tabela (delež višine), če črt ni
TESSERACT_JEZIK = "slv"
# ------------------------------------------------------------------------------


def doloci_vrsto_zadeve(slika):
    """Zelena oznaka v pasu na vrhu = stvarna zadeva, sicer osebna."""
    visina, sirina = slika.shape[:2]
    y1, y2 = 5, min(21, visina)
    x1, x2 = 10, sirina - 10
    if y2 <= y1 or x2 <= x1:
        return "osebna zadeva"
    pas = slika[y1:y2, x1:x2]
    hsv = cv2.cvtColor(pas, cv2.COLOR_BGR2HSV)
    zelena = cv2.inRange(hsv, (35, 50, 30), (90, 255, 255))
    if any(cv2.countNonZero(v) >= 15 for v in zelena):
        return "stvarna zadeva"
    crna = cv2.inRange(cv2.cvtColor(pas, cv2.COLOR_BGR2GRAY), 0, 80)
    if any(cv2.countNonZero(v) >= 15 for v in crna):
        return "stvarna zadeva"
    return "osebna zadeva"


def odstrani_crte(original):
    """Odstrani zelene ter sive/črne vodoravne in navpične črte (inpaint).
    Vrne (očiščena slika, maska črt)."""
    visina, sirina = original.shape[:2]
    hsv = cv2.cvtColor(original, cv2.COLOR_BGR2HSV)
    zelene = cv2.inRange(hsv, np.array(ZELENA_SPODNJA), np.array(ZELENA_ZGORNJA))

    sive = cv2.inRange(hsv, np.array([0, 0, 0]), np.array([179, 140, 245]))
    modra = cv2.inRange(hsv, np.array([90, 60, 20]), np.array([140, 255, 255]))
    sive = cv2.subtract(sive, modra)  # modri rokopis ne sme biti "črta"

    vod = cv2.morphologyEx(sive, cv2.MORPH_OPEN, cv2.getStructuringElement(
        cv2.MORPH_RECT, (max(15, sirina // JEDRO_VODORAVNO_DELEZ), 1)))
    nav = cv2.morphologyEx(sive, cv2.MORPH_OPEN, cv2.getStructuringElement(
        cv2.MORPH_RECT, (1, max(15, visina // 8))))

    maska = cv2.bitwise_or(zelene, cv2.bitwise_or(vod, nav))
    return cv2.inpaint(original, maska, 3, cv2.INPAINT_TELEA), maska


def najdi_vodoravne_crte(slika, prag_deleza=PRAG_DELEZA):
    """Vrne y-koordinate vodoravnih črt (zaporedne vrstice iste črte združene)."""
    sivina = cv2.cvtColor(slika, cv2.COLOR_BGR2GRAY)
    _, bin_inv = cv2.threshold(sivina, 180, 255, cv2.THRESH_BINARY_INV)
    sirina = slika.shape[1]
    jedro = cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, sirina // 10), 1))
    vodoravne = cv2.morphologyEx(bin_inv, cv2.MORPH_OPEN, jedro)
    bele = np.count_nonzero(vodoravne == 255, axis=1)
    kandidati = np.where(bele >= sirina * prag_deleza)[0]
    if len(kandidati) == 0:
        return []
    skupine = np.split(kandidati, np.where(np.diff(kandidati) > 1)[0] + 1)
    return [int(round(s.mean())) for s in skupine]


def zdruzi_blizke(crte, razmak=12):
    """Črte, ki so si bližje kot `razmak` px, so ena črta (zaradi nagiba skena se včasih razdvojijo)."""
    rezultat = []
    for y in sorted(crte):
        if rezultat and y - rezultat[-1][-1] <= razmak:
            rezultat[-1].append(y)
        else:
            rezultat.append([y])
    return [int(round(sum(g) / len(g))) for g in rezultat]


def poisci_crte_tabele(crte):
    """Zaporedje >= 3 približno enakomerno razmaknjenih črt od spodaj navzgor (kartice,
    kjer so tudi črte vrstic čez celo širino). Če jih ni, vrne prazen seznam."""
    if len(crte) < 3:
        return []
    obratno = sorted(crte, reverse=True)
    razmik = obratno[0] - obratno[1]
    izbrane = [obratno[0], obratno[1]]
    for y in obratno[2:]:
        r = izbrane[-1] - y
        if 0.6 * razmik <= r <= 1.6 * razmik:
            izbrane.append(y)
            razmik = (izbrane[0] - izbrane[-1]) / (len(izbrane) - 1)
        else:
            break
    return sorted(izbrane) if len(izbrane) >= 3 else []


def izrezi_kartico(original, ociscena, stevilo_vrstic=6):
    """Razreže kartico na glavo (levo/desno), tabelo in vrstice.

    1) Če so črte vrstic čez celo širino (enakomeren razmik), vrstice režemo po njih.
    2) Sicer (črte vrstic so kratki odseki po stolpcih) vzamemo zgornjo in spodnjo črto tabele
       (zadnji dve polni črti) in višino enakomerno razdelimo na `stevilo_vrstic`.
    3) Če ni ničesar, uporabimo GLAVA_DELEZ."""
    visina, sirina = original.shape[:2]
    crte = zdruzi_blizke([y for y in najdi_vodoravne_crte(original) if y > visina * 0.12])

    enakomerne = poisci_crte_tabele(crte)
    if enakomerne:
        zgoraj, spodaj, meje_vrstic = enakomerne[0], enakomerne[-1], enakomerne
    else:
        if len(crte) >= 2:
            zgoraj, spodaj = crte[-2], crte[-1]
        else:
            zgoraj, spodaj = int(visina * GLAVA_DELEZ), visina - 1
        korak = (spodaj - zgoraj) / stevilo_vrstic
        meje_vrstic = [round(zgoraj + i * korak) for i in range(stevilo_vrstic + 1)]

    glava = ociscena[0:zgoraj, :]
    tretjina = int(sirina * GLAVA_DELITEV)
    glava_levo = ociscena[0:zgoraj, 0:tretjina]
    glava_desno = ociscena[0:zgoraj, tretjina:]
    tabela = ociscena[zgoraj:spodaj, :]

    vrstice = []
    for y1, y2 in zip(meje_vrstic[:-1], meje_vrstic[1:]):
        y1, y2 = y1 + 2, y2 - 2
        if y2 - y1 >= 10:
            vrstice.append(ociscena[y1:y2, :])
    return {"glava": glava, "glavaLevo": glava_levo, "glavaDesno": glava_desno,
            "tabela": tabela, "vrstice": vrstice,
            "meje": {"zgoraj": int(zgoraj), "spodaj": int(spodaj), "crteVrstic": [int(y) for y in meje_vrstic]}}


def binariziraj_sliko(slika, prag=PRAG_BINARIZACIJE, metoda="adaptive"):
    """Črna pisava na belem ozadju (primerno za OCR)."""
    sivina = cv2.cvtColor(slika, cv2.COLOR_BGR2GRAY) if slika.ndim == 3 else slika
    if metoda == "binary":
        return cv2.threshold(sivina, prag, 255, cv2.THRESH_BINARY)[1]
    if metoda == "adaptive":
        return cv2.adaptiveThreshold(sivina, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                     cv2.THRESH_BINARY, ADAPTIVNI_BLOK, ADAPTIVNI_C)
    raise ValueError("Neznana metoda binarizacije.")


def _najdi_tesseract():
    """Poišče tesseract.exe: spremenljivka TESSERACT_CMD, običajne mape (tudi namestitev 'samo zame'), PATH."""
    import os
    import shutil
    kandidati = [
        os.environ.get("TESSERACT_CMD", ""),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Tesseract-OCR", "tesseract.exe"),
        os.path.join(os.path.expanduser("~"), "Tesseract-OCR", "tesseract.exe"),
    ]
    for k in kandidati:
        if k and os.path.exists(k):
            return k
    return shutil.which("tesseract")


def prepoznaj_tesseract(slika, jezik=TESSERACT_JEZIK, psm=6):
    import os
    import pytesseract
    exe = _najdi_tesseract()
    if exe:
        pytesseract.pytesseract.tesseract_cmd = exe
    # Slovenski jezikovni podatki v projektu (seminarska\tessdata\slv.traineddata) imajo prednost,
    # da deluje tudi, če jih namestitev Tesseracta ni vsebovala.
    mapa = Path(__file__).resolve().parent.parent / "tessdata"
    if (mapa / f"{jezik}.traineddata").exists():
        os.environ["TESSDATA_PREFIX"] = str(mapa)
    return pytesseract.image_to_string(slika, lang=jezik, config=f"--oem 3 --psm {psm}").strip()


def prepoznaj_glavo(slika, jezik=TESSERACT_JEZIK):
    """Tipkano glavo bere najbolje: siva slika, povečava x2, psm 4
    (najboljša nastavitev v rezultati\\tesseract\\tesseract_poskusi.json na 22 izrezih; psm 4 je bil boljši od psm 6,
    adaptivni prag je bil najslabši)."""
    siva = cv2.cvtColor(slika, cv2.COLOR_BGR2GRAY) if slika.ndim == 3 else slika
    siva = cv2.resize(siva, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    return prepoznaj_tesseract(siva, jezik, psm=4)


def obdelaj_kartico(pot, izseki=str(Path(__file__).resolve().parent.parent / "rezultati" / "kartice"), stevilo_vrstic=6, ocr=True, jezik=TESSERACT_JEZIK):
    pot = Path(pot)
    original = cv2.imread(str(pot))
    if original is None:
        raise FileNotFoundError(f"Slike ni mogoče odpreti: {pot}")

    mapa = Path(izseki) / pot.stem
    (mapa / "vrstice").mkdir(parents=True, exist_ok=True)
    # Ostanki prejšnjega zagona (npr. več vrstic kot zdaj) ne smejo ostati v mapi.
    for podmapa in ("vrstice", "binarizirano"):
        for stara in (mapa / podmapa).glob("vrstica_*"):
            stara.unlink()

    vrsta = doloci_vrsto_zadeve(original)
    ociscena, maska = odstrani_crte(original)
    deli = izrezi_kartico(original, ociscena, stevilo_vrstic)

    cv2.imwrite(str(mapa / "brez_crt.jpg"), ociscena)
    cv2.imwrite(str(mapa / "maska.png"), maska)
    for ime in ("glava", "glavaLevo", "glavaDesno", "tabela"):
        cv2.imwrite(str(mapa / f"{ime}.jpg"), deli[ime])
    mapa_bin = mapa / "binarizirano"
    mapa_bin.mkdir(parents=True, exist_ok=True)
    for i, v in enumerate(deli["vrstice"], start=1):
        cv2.imwrite(str(mapa / "vrstice" / f"vrstica_{i:02d}.png"), v)
        # Binarizirane vrstice: v istem slogu kot učna množica (to dobi TrOCR) in v mapi,
        # ki jo išče aplikacija za označevanje: <kartica>\binarizirano\vrstica_XX.jpg
        cv2.imwrite(str(mapa_bin / f"vrstica_{i:02d}.jpg"), binariziraj_sliko(v))

    rezultat = {
        "kartica": pot.name,
        "vrstaZadeve": vrsta,
        "meje": deli["meje"],
        "izseki": str(mapa),
        "tesseract": {},
    }
    if ocr:
        # glava in tabela: psm 6 (blok), vrstice: psm 7 (ena vrstica)
        rezultat["tesseract"]["glava"] = prepoznaj_glavo(deli["glavaDesno"], jezik)
        rezultat["tesseract"]["tabela"] = prepoznaj_tesseract(binariziraj_sliko(deli["tabela"]), jezik, psm=6)
        rezultat["tesseract"]["vrstice"] = [
            prepoznaj_tesseract(binariziraj_sliko(v), jezik, psm=7) for v in deli["vrstice"]
        ]
    (mapa / "rezultat.json").write_text(json.dumps(rezultat, ensure_ascii=False, indent=2), encoding="utf-8")
    return rezultat


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("slika")
    ap.add_argument("--izseki", default=str(Path(__file__).resolve().parent.parent / "rezultati" / "kartice"))
    ap.add_argument("--vrstice", type=int, default=6)
    ap.add_argument("--brez-ocr", action="store_true")
    ap.add_argument("--jezik", default=TESSERACT_JEZIK)
    a = ap.parse_args()
    print(json.dumps(obdelaj_kartico(a.slika, a.izseki, a.vrstice, not a.brez_ocr, a.jezik), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
