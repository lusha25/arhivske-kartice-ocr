# Stanje projekta (20. 12. 2026)

Seminarska naloga: Avtomatizirana obdelava in prepoznavanje arhivskih kartic.
Ta datoteka povzema, kaj je narejeno, da lahko delo nadaljujemo (tudi v novem pogovoru ali na GitHubu).

## 1. Struktura mape `seminarska`

| Pot | Vsebina |
|---|---|
| `csharp\ArhivskeKartice.sln` + `csharp\ArhivskeKartice\` | WPF aplikacija (.NET 8). Zavihka: **Uporaba** (razrez + prepoznava + CER/WER) in **Označevanje podatkov** |
| `python\` | `kartica.py` (razrez, Tesseract), `obdelaj.py` (kliče ga aplikacija), `predobdelava.py`, `ucenje_trocr.py`, `test_trocr.py`, `preveri_zbirko.py`, `tesseract_poskusi.py`, `povzetek.py`, `ocr.py` (prvotni program), `prenesi_model.py`, `trocr_predict.py` |
| `ucenje\` | `evidenca.csv`, `train.csv`, `validation.csv`, `test.csv`, `slike\` (kopije označenih vrstic `uNNNNN.jpg`) |
| `modeli\` | `trocr-base-handwritten` (prednaučeni), `trocr-arhiv-2` (učeni) |
| `referenca\tipkano.csv` | referenčni prepisi glave za Tesseract |
| `primeri\` | kartice za Tesseract poskuse |
| `rezultati\` | vsi rezultati (`trocr\`, `tesseract\`, `zbirka\`, `ucenje\`, `kartice\`, `povzetek.md`) |
| `tessdata\slv.traineddata` | slovenščina za Tesseract (prenese jo `zazeni_vse.bat`) |
| `zazeni_vse.bat` | namesti knjižnice, preveri zbirko, testira modele, poskusi Tesseract, naredi povzetek |
| `_za_brisanje\` | stare datoteke, ki jih lahko izbrišeš |

Okolje: Windows brez skrbniških pravic, `.venv` (Python 3.14, torch 2.11 + CUDA 12.8, transformers 5.27.1, jiwer, pandas, opencv, pytesseract), GPU RTX 5070. Tesseract je nameščen. Visual Studio odpre `csharp\ArhivskeKartice.sln`; rezerva je `csharp\zazeni.bat`.

## 2. Modeli

| Model | Kako je nastal | Stanje |
|---|---|---|
| `trocr-base-handwritten` | prednaučeni Microsoft | uporabljen kot izhodišče |
| `trocr-arhiv-1` | prvo učenje | okvarjen, v `_za_brisanje` |
| `trocr-arhiv-2` | `--epohe 15 --batch 4 --lr 3e-5 --obrezi --augmentacija`, 22 učnih vrstic (8 kartic), 3 validacijske (1 kartica); najboljša epoha 8, eval loss 0,5218 | izhodišče za `trocr-arhiv-4` |
| `trocr-arhiv-3`, `-5`, `-6` | glej poglavje 3c | slabši ali enakovredni |
| `trocr-arhiv-4` | nadaljevanje iz `trocr-arhiv-2`, 56 vrstic, 10 epoh, lr 2e-5 | **končni model (CER 0,158)**; v aplikaciji ga izberi ročno |

Nove modele ustvari samo `ucenje_trocr.py`. Brez `--izhod` ustvari naslednji prosti `modeli\trocr-arhiv-N` in nikoli ne prepiše obstoječega. Testiranje modelov ne ustvari. Parametri učenja so v `rezultati\ucenje\<model>.json`.

## 3. Rezultati do zdaj

**TrOCR, testna skupina (5 vrstic, 2 kartici):**

| Model | CER | WER |
|---|---|---|
| Prednaučeni, brez obrezovanja | 2,576 | 2,111 |
| Prednaučeni, z obrezovanjem | 1,394 | 1,778 |
| `trocr-arhiv-2`, z obrezovanjem | 0,212 | 0,556 |

Prednaučeni model na vseh 30 vrsticah: CER 2,926 brez obrezovanja, 1,473 z obrezovanjem.
Napake učenega modela: mešanje števk (`23 /2`, `19/P`) in oblika `SK dd/mm`.

**Tesseract (glava kartice, 2 izreza, 1 kartica):** najboljše siva slika, povečava 2, CER 0,018 in WER 0,059. Adaptivni prag je najslabši (CER 0,073 do 0,155). Vrstice za Tesseract niso ocenjene.

## 3b. Rezultati po razširitvi zbirke (20. 12. 2026, 16:15)

Zbirka: 88 uporabnih vrstic. train 56 (27 kartic), validation 12 (5 kartic), test 20 (10 kartic). Nobena kartica ni v dveh skupinah, manjkajočih slik ni. Edini nepreverjen zapis: `u00136` (`SK 29/8`, validation).

Test na 20 vrsticah, `--obrezi`:

| Model | CER | WER | Pravilnih |
|---|---|---|---|
| `trocr-base-handwritten` | 3,549 | 2,861 | 0/20 |
| `trocr-arhiv-2` | 0,286 | 0,556 | 5/20 |

Napake `trocr-arhiv-2`:
- zamenjava števk: `23/12` kot `23 /2`, `1/7` kot `14/`, `17/2` kot `19/2`, `22/4` kot `23/4`, `6/3` kot `6/6`, `18/3` kot `13/6`
- zamenjava začetka vrstice: `aa` kot `SK`, `Reš` kot `aa` ali `SK`, `1993` kot `SK 9/6` ali `1991`
- manjkajoča končna pika (`SK 27.5.` kot `SK 27.5`)
- `Sk` v prepisu proti `SK` v izpisu (nedosledno pisanje v zbirki)

Sklep: prednaučeni model izpisuje angleško besedilo, učeni model je bistveno boljši. Naslednji korak: `trocr-arhiv-3` (učenje iz prednaučenega modela na 56 vrsticah) in po potrebi `trocr-arhiv-4` (nadaljevanje iz `trocr-arhiv-2`, `--model modeli\trocr-arhiv-2`), primerjava na isti testni skupini.

## 3c. Primerjava modelov na 20 testnih vrsticah (20. 12. 2026, 16:30)

| Model | Učenje | Najboljša epoha (izbira po eval loss) | CER | WER | Pravilnih |
|---|---|---|---|---|---|
| `trocr-base-handwritten` | brez | | 3,549 | 2,861 | 0/20 |
| `trocr-arhiv-2` | iz prednaučenega, 22 vrstic, 15 epoh, lr 3e-5 | 8 | 0,286 | 0,556 | 5/20 |
| `trocr-arhiv-3` | iz prednaučenega, 56 vrstic, 15 epoh, lr 3e-5 | 3 (val CER 0,176) | 0,429 | 0,667 | 3/20 |
| `trocr-arhiv-4` | iz `trocr-arhiv-2`, 56 vrstic, 10 epoh, lr 2e-5 | 4 (val CER 0,122) | **0,158** | **0,361** | **9/20** |
| `trocr-arhiv-5` | kot arhiv-4, izbira epohe po val CER | 5 (val CER 0,122) | 0,195 | 0,389 | 9/20 |
| `trocr-arhiv-6` | kot arhiv-3 (iz prednaučenega, 15 epoh, lr 3e-5), izbira epohe po val CER | 11 (val CER 0,135) | 0,180 | 0,389 | 8/20 |

Končni model: `trocr-arhiv-4` (nadaljevanje iz `trocr-arhiv-2`). Razlike med arhiv-4, -5 in -6 so 3 do 5 znakov od 133 (v mejah šuma pri 20 vrsticah).

Izbira epohe po val CER je pri učenju iz prednaučenega modela popravila CER z 0,429 (`trocr-arhiv-3`) na 0,180 (`trocr-arhiv-6`). Pri nadaljevanju iz `trocr-arhiv-2` ni pomagala (0,158 proti 0,195).

Skupne napake novejših modelov: `aa 28/9` vedno prebrano kot `Reš ?/10`, `Sk 2/2` kot `SK 21/2` (preveri prepis `u00231`), `SK 14/9` nikoli pravilno, `1993` kot `1992` ali `1991`.

`trocr-arhiv-3`: izbira epohe po eval loss je izbrala epoho 3, ko model še ni naučen (val CER 0,176). Pozneje je val CER padel na 0,135 (epohe 5, 9, 10, 11), eval loss pa je rasel. Model je `1993` trikrat zamenjal z `Reš 11/4`. Eval loss na 12 validacijskih vrsticah ni zanesljiv izbirni kriterij. Dodana je izbira `--izbira cer` v `ucenje_trocr.py`.

Napake `trocr-arhiv-4`: zamenjava števk (`1/7` kot `11/7`, `14/9` kot `19/P`, `14/1` kot `11/1`, `12/3` kot `2/3`, `25.4.` kot `25.1`, `18/3` kot `13/3`), pika zamenjana s poševnico (`12.3.` kot `12/3`), manjkajoča končna pika (`27.5.`), napačna kratica (`aa 28/9` kot `Reš 11/10`).

Opozorilo: med štirimi modeli je bil izbran najboljši na testni skupini z 20 vrsticami, zato je ocena nekoliko optimistična.

## 3d. Tesseract na tipkanem besedilu (20. 12. 2026, 20:32)

Referenca: `referenca\tipkano.csv`, 11 kartic (Primer kartoteke, 021.05, 021.11, 350.03, 350.07, 353.03, 353.09, 353.13, 403.01, 403.27, 403.31), 22 izrezov glave (11 levo, 11 desno), prepisi ročno popravljeni. Preizkušenih 30 kombinacij (5 predobdelav × povečava x1/x2 × psm 4/6/11).

| Nastavitev | CER | WER |
|---|---|---|
| **siva, x2, psm 4 (najboljša)** | **0,332** | **0,803** |
| otsu, x2, psm 4 | 0,344 | 0,847 |
| siva, x1, psm 4 | 0,352 | 0,861 |
| siva, x2, psm 6 (prejšnja nastavitev v aplikaciji) | 0,393 | 0,978 |
| adaptivni prag, x2, psm 6 | 0,712 | 1,810 |
| prag 150, x2, psm 11 (najslabša) | 0,843 | 2,204 |

Po poljih (siva x2 psm 4): levo (številka kartice) CER 0,805 / WER 1,045; desno (naslov) CER 0,283 / WER 0,757.

Ugotovitve:
- psm 4 je boljši od psm 6 in 11; povečava x2 pomaga pri sivi sliki, pri fiksnem pragu 150 škodi. Adaptivni prag je najslabši (uniči tanke tipkane črke). `kartica.py` zdaj uporablja psm 4.
- Naslovi so prebrani dobro, kadar je izrez čist (5 od 11 skoraj brez napak). Levo polje je slabo: `403`→`Ho3`/`ho3`, `350`→`320`, `350 4/87` ni prebrano.
- Glavni vzrok napak je razrez, ne Tesseract: izrezi vsebujejo ostanke merilne skale (`V V V 0 1 2 3…`), rokopisne pripise (`SK 7`) in madeže, ki jih Tesseract prebere kot besedilo.
- Omejitev: 22 izrezov z 11 kartic, prepisi enega avtorja.

## 4. Kje se uporablja Tesseract
- `python\ocr.py`: prvotni program, bere celo sliko
- `python\kartica.py`: `prepoznaj_tesseract`, `prepoznaj_glavo` (siva, povečava 2, psm 4), `obdelaj_kartico` (tabela psm 6, vrstice psm 7)
- `python\obdelaj.py`: glava (levi in desni del) in vsaka neprazna vrstica (psm 7); prikazano v aplikaciji pod besedilom TrOCR
- `python\tesseract_poskusi.py`: 5 predobdelav, 2 povečavi, 3 načini strani, izračun CER/WER
- `zazeni_vse.bat`: koraka 0b (prenos slovenščine) in 4 (poskusi)

## 5. Aplikacija: CER/WER
V zavihku Uporaba po obdelavi popraviš besedilo v poljih, da je pravilno. Gumb **Izračunaj CER/WER** primerja pravilno besedilo z izvirnim izpisom modela (TrOCR za vrstice, Tesseract za glavo). Rezultat je pod seznamom vrstic in se ob »Shrani JSON« zapiše v `rezultat_potrjen.json` v polje `ocena`. Koda je v `Metrika.cs` in je še nisem prevedel; preveri v Visual Studiu.

## 6. Podatki in znane napake
- 11 kartic v učni zbirki: 021.01, 021.03, 350.03, 403.01, .03, .05, .07, .09, .11, .13, .17.
- Skupine: učna 22 vrstic (8 kartic), validacijska 3 (1 kartica), testna 5 (2 kartici) in nove vrstice kartice `Primer kartoteke`.
- Zapis 187 (`403.17`, `vrstica_05`, `Reš 15/4`) nima skupine in slike. Odpri v zavihku Označevanje in izberi `train`, ali pusti.
- Zapis 192 (`SK 12.3.`) je preverjen, a brez skupine.
- Vsaj 12 zapisov je »nepreverjeno«, med njimi testni `u00175` do `u00178`. `u00177` (`1993`) je dvomljiv. Preveri v zavihku Označevanje.
- Pot `D:\Arhiv NG\ZaVaje` obstaja samo kot besedilo v `evidenca.csv`. Slike so že v `ucenje\slike`.

## 7. Kaj sledi
1. Nove testne kartice od profesorice (21. 12. 2026): ne dajaj jih v `ucenje\slike`. Razreži jih (`kartica.py` ali aplikacija), v zavihku Označevanje vpiši prepise in izberi skupino. Vse vrstice iste kartice morajo imeti isto skupino. Cilj: vsaj 20 testnih vrstic iz kartic, ki jih model ni videl.
2. `python python\preveri_zbirko.py --ustvari-csv`
3. Novo učenje: `python python\ucenje_trocr.py --epohe 15 --batch 4 --lr 3e-5 --obrezi --augmentacija` (nastane naslednji `trocr-arhiv-N`)
4. Test: `python python\test_trocr.py --modeli modeli\trocr-base-handwritten modeli\trocr-arhiv-2 modeli\trocr-arhiv-3 --obrezi`
5. Več kartic za Tesseract: dodaj v `primeri\`, nato `python python\tesseract_poskusi.py --pripravi --karte primeri`, popravi `referenca\tipkano.csv` in zaženi brez `--pripravi`.
6. `python python\povzetek.py` osveži `rezultati\povzetek.md`.
7. Dokumentacija (8 točk) še ni napisana.
8. GitHub: `README.md` ima seznam za oddajo. `.gitignore` izključuje `.venv`, `modeli`, `hf_cache`, `bin`, `obj`, `_za_brisanje`; modele je treba opisati ali ponuditi ločeno.

## 8. Pri zagovoru v šoli
Nove kartice daj v novo mapo (npr. `seminarska\kartice`), ne v `ucenje\slike`. V zavihku Uporaba izberi mapo, kartico in model (izberi ga ročno; privzet je najvišji N, ni nujno najboljši), klikni Obdelaj in po potrebi Izračunaj CER/WER. Potrebuješ Python okolje, Tesseract, model (okoli 1,3 GB) in .NET; najzanesljiveje je z lastnim prenosnikom.
