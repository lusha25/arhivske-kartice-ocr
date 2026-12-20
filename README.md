# Avtomatizirana obdelava in prepoznavanje arhivskih kartic

C# (WPF) aplikacija pokliče Python: OpenCV razreže kartico, Tesseract prebere tipkano besedilo, TrOCR (dodatno učen na lastni množici) ročno pisavo. Rezultat se prikaže v oknu in shrani v JSON.

**Dokumentacija (točke 1 do 8 iz navodil): [DOKUMENTACIJA.md](DOKUMENTACIJA.md).** Navodila za oba zavihka aplikacije (kaj naredi vsak gumb) so v [APLIKACIJA.md](APLIKACIJA.md). Podroben dnevnik meritev je v [STANJE.md](STANJE.md).

Glavni rezultati: TrOCR na 20 testnih vrsticah (testne kartice niso v učni množici): prednaučeni model CER 3,549, najboljši dodatno učen model `trocr-arhiv-4` CER 0,158. Tesseract na tipkanem besedilu glave: CER 0,332 (siva slika, povečava 2, psm 4).

## Zgradba map
```
seminarska\
  csharp\ArhivskeKartice\     WPF aplikacija (odpri csharp\ArhivskeKartice.sln, F5; ali csharp\zazeni.bat)
  python\                     vsi programi v Pythonu
  ucenje\                     učna množica: slike\, evidenca.csv, train.csv, validation.csv, test.csv
  referenca\                  referenčni prepisi tipkanega besedila (tipkano.csv)
  primeri\                    primer cele kartice za preizkus aplikacije
  modeli\                     modeli (se ne nalagajo na GitHub, glej prenesi_model.py)
  rezultati\                  VSI rezultati na enem mestu
    trocr\                      CER/WER modelov TrOCR (JSON)
    tesseract\                  poskusi s Tesseractom (tesseract_poskusi.json)
    ucenje\                     potek učenja (train/eval loss po epohah)
    zbirka\                     poročilo o preverjanju učne množice
    kartice\<kartica>\          izrezi in JSON rezultati prepoznave posamezne kartice
    povzetek.md                 vse skupaj v eni preglednici (python\povzetek.py)
  zazeni_vse.bat              požene vse meritve (preverjanje, test, Tesseract, povzetek)
```

## Namestitev
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U huggingface_hub transformers torch pillow pandas accelerate jiwer pytesseract opencv-python
python python\prenesi_model.py
```
Za grafično kartico NVIDIA (RTX 50xx) namesti torch s CUDA: `python -m pip install torch --index-url https://download.pytorch.org/whl/cu128`.
Tesseract (UB Mannheim, 64 bit) namesti v `C:\Program Files\Tesseract-OCR` in označi jezik **Slovenian**.

## Postopek dela
1. **Označevanje** (zavihek »Označevanje podatkov« v WPF aplikaciji): izrezi vrstic > `ucenje\evidenca.csv` (+ `train.csv`, `validation.csv`, `test.csv`). Vse vrstice iste kartice morajo biti v isti skupini.
2. **Preverjanje zbirke:** `python python\preveri_zbirko.py --ustvari-csv` (manjkajoče slike, kartice v več skupinah, dvomljivi prepisi; zapiše tudi train/validation/test.csv).
3. **Izhodišče (prednaučeni model, test):** `python python\test_trocr.py --modeli modeli\trocr-base-handwritten --obrezi`
4. **Učenje:** `python python\ucenje_trocr.py --epohe 15 --batch 4 --lr 3e-5 --obrezi --augmentacija` (nov model se samodejno imenuje `trocr-arhiv-N`; drugo ime z `--izhod`)
5. **Preizkus po učenju (test skupina, ločena od učnih):** `python python\test_trocr.py --modeli modeli\trocr-base-handwritten modeli\trocr-arhiv-3 --obrezi`
6. **Izboljšanje:** dodaj označene vrstice, kjer model dela napake, uči znova (naslednji `trocr-arhiv-N`), preizkusi na isti testni skupini.
7. **Tesseract (tipkano besedilo):**
   - `python python\tesseract_poskusi.py --pripravi --karte "pot\do\kartic"` pripravi predlog `referenca\tipkano.csv`; popravi ga ročno.
   - `python python\tesseract_poskusi.py --karte "pot\do\kartic"` preizkusi 5 predobdelav x 2 povečavi x 3 načine strani in izračuna CER/WER.
8. **Povzetek:** `python python\povzetek.py` > `rezultati\povzetek.md`.
9. **Aplikacija** (podrobno v `APLIKACIJA.md`): izbereš sliko kartice, »Obdelaj«; Python (`python\obdelaj.py`) vrne JSON. Glava in tipkane vrstice: Tesseract, vrstice: TrOCR. Popravke lahko shraniš z »Shrani JSON« (`rezultati\kartice\<kartica>\rezultat_potrjen.json`).

Koraki 2, 3, 5 (z obstoječim modelom), 7 in 8 so zbrani v `zazeni_vse.bat`.

`ocr.py` je prvotni Tesseract program (celotna slika), ostaja kot osnova za razvoj.

## Dokumentacija (točke 1-8 iz navodil)
Vse je v [DOKUMENTACIJA.md](DOKUMENTACIJA.md): opis problema in tehnologij, arhitektura (C# kliče Python, JSON na stdout), obdelava slik, modeli (Tesseract, TrOCR), učna množica in poskusi, rezultati CER/WER, primerjava in analiza napak, kritična ocena.

## Kontrolni seznam oddaje (GitHub)
- [ ] izvorna koda C# (`csharp\`) in Python (`python\`)
- [ ] navodila za model (`prenesi_model.py`); učenega modela ne dodajaj, če je prevelik (okoli 1,3 GB)
- [ ] učna množica: `ucenje\slike`, `evidenca.csv`, `train.csv`, `validation.csv`, `test.csv`
- [ ] referenčni prepisi (`referenca\`)
- [ ] rezultati v JSON (`rezultati\`)
- [x] dokumentacija (`DOKUMENTACIJA.md`)
- [ ] aplikacija deluje na novi, nevidni kartici
