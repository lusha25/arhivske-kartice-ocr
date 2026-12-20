# Dokumentacija: Avtomatizirana obdelava in prepoznavanje arhivskih kartic

Seminarska naloga pri programiranju. Avtor: Luka. Stanje: 20. 12. 2026.

Povezane datoteke: [README.md](README.md) (postopek dela in namestitev), [APLIKACIJA.md](APLIKACIJA.md) (navodila za oba zavihka aplikacije), [STANJE.md](STANJE.md) (podrobni dnevnik meritev).

## Kazalo
1. [Opis problema in uporabljenih tehnologij](#1-opis-problema-in-uporabljenih-tehnologij)
2. [Arhitektura rešitve in komunikacija med C# in Pythonom](#2-arhitektura-rešitve-in-komunikacija-med-c-in-pythonom)
3. [Postopki obdelave slik](#3-postopki-obdelave-slik)
4. [Uporabljeni OCR/HTR modeli](#4-uporabljeni-ocrhtr-modeli)
5. [Učna množica in eksperimenti](#5-učna-množica-in-eksperimenti)
6. [Rezultati vrednotenja (CER, WER)](#6-rezultati-vrednotenja-cer-wer)
7. [Primerjava rezultatov in analiza napak](#7-primerjava-rezultatov-in-analiza-napak)
8. [Kritična ocena, omejitve in možnosti izboljšav](#8-kritična-ocena-omejitve-in-možnosti-izboljšav)
9. [Kratka navodila za uporabo in ponovitev](#9-kratka-navodila-za-uporabo-in-ponovitev)

---

## 1. Opis problema in uporabljenih tehnologij

**Problem.** Arhivske kartice (skenirane slike) vsebujejo v glavi tipkano besedilo (številka zadeve, naslov), v tabeli pa ročno ali tipkano napisane vrstice (npr. `SK 27/5`, `Reš 17/2`, `aa 28/9`). Cilj je aplikacija, ki za izbrano kartico samodejno:
1. določi vrsto zadeve,
2. razreže kartico na glavo in vrstice,
3. prebere tipkano besedilo (Tesseract) in rokopis (TrOCR),
4. rezultat prikaže v oknu in shrani v strukturirano datoteko JSON.

Poseben poudarek je na rokopisu: pripravljena je lastna označena učna množica, prednaučeni model je dodatno učen in primerjan z originalom na ločenih testnih podatkih.

**Tehnologije.**

| Področje | Orodje |
|---|---|
| Aplikacija | C#, .NET 8, WPF (Visual Studio) |
| Obdelava slik | Python 3.14, OpenCV, NumPy, Pillow |
| Tipkano besedilo | Tesseract OCR (slovenski model `slv`), `pytesseract` |
| Rokopis | TrOCR (`microsoft/trocr-base-handwritten`), Hugging Face `transformers`, PyTorch (CUDA 12.8, bf16) |
| Metrike | `jiwer` (CER, WER med učenjem) in lastna Levenshteinova implementacija (`tesseract_poskusi.py`, `Metrika.cs`) |
| Podatki | `pandas`, CSV (`;`, UTF-8) |
| Strojna oprema | GPU NVIDIA RTX 5070, CPU Ryzen 5 5600X |

---

## 2. Arhitektura rešitve in komunikacija med C# in Pythonom

```mermaid
flowchart LR
    A[WPF aplikacija<br/>C#] -- "zažene proces:<br/>python obdelaj.py slika --model ..." --> B[obdelaj.py]
    B --> C[kartica.py<br/>OpenCV razrez]
    C --> D[(izrezi:<br/>glavaLevo, glavaDesno,<br/>binarizirano/vrstica_XX.jpg)]
    B --> E[Tesseract<br/>glava + tipkane vrstice]
    B --> F[TrOCR<br/>rokopis vrstic]
    B -- "JSON na stdout (UTF-8)" --> A
    A --> G[prikaz v oknu,<br/>popravki, CER/WER]
    G --> H[rezultat_potrjen.json]
```

**Komunikacija.** C# aplikacija iz mape projekta (poišče `python\obdelaj.py`) zažene Python proces z potjo do slike in imenom modela. Python na **stdout** zapiše samo en JSON objekt (UTF-8), vse ostalo (opozorila knjižnic, napake) gre na **stderr**, da JSON ostane čist. Ob napaki Python vrne izhodno kodo 1 in sporočilo na stderr, aplikacija pa ga prikaže uporabniku.

**Struktura JSON** (`rezultat_aplikacija.json`, po popravkih `rezultat_potrjen.json`):
```json
{
  "kartica": "403.31.jpg",
  "vrstaZadeve": "stvarna zadeva",
  "izseki": "rezultati/kartice/403.31",
  "model": "trocr-arhiv-4",
  "glava": { "levo": "403 5/89", "desno": "STANOVANJSKA ZADRUGA ...", "slika": "...", "napaka": "" },
  "vrstice": [
    { "stevilka": 1, "prazna": false, "besedilo": "Reš 29/4", "tesseract": "...", "slika": "..." }
  ],
  "napake": [],
  "ocena": { "cerRokopis": 0.0, "werRokopis": 0.0, "cerGlava": 0.0, "werGlava": 0.0 }
}
```
Polje `ocena` nastane šele, ko uporabnik popravi besedilo in klikne **Izračunaj CER/WER**.

**Moduli Pythona.**

| Datoteka | Naloga |
|---|---|
| `python\obdelaj.py` | celoten postopek za eno kartico; kliče ga C# |
| `python\kartica.py` | vrsta zadeve, odstranjevanje črt, razrez, binarizacija, Tesseract |
| `python\predobdelava.py` | obrezovanje vrstic na besedilo, zaznava praznih vrstic, augmentacija |
| `python\ucenje_trocr.py` | dodatno učenje TrOCR, validacija po epohah, shranjevanje najboljše epohe |
| `python\test_trocr.py` | CER/WER modelov na testni skupini |
| `python\preveri_zbirko.py` | preverjanje učne množice, ustvari `train/validation/test.csv` |
| `python\tesseract_poskusi.py` | primerjava predobdelav in nastavitev Tesseracta |
| `python\povzetek.py` | zbere rezultate v `rezultati\povzetek.md` |

**Aplikacija ima dva zavihka**: *Uporaba* (obdelava kartice, prikaz, popravki, CER/WER, shranjevanje JSON) in *Označevanje podatkov* (priprava učne množice). Podrobnosti so v [APLIKACIJA.md](APLIKACIJA.md).

---

## 3. Postopki obdelave slik

Postopek je v `python\kartica.py`, vsi parametri so zbrani na vrhu datoteke.

1. **Določitev vrste zadeve** (`doloci_vrsto_zadeve`): v ozkem pasu na vrhu kartice (y = 5 do 21 px) iščemo zeleno oznako (HSV). Če je (ali če je dovolj temnih pikslov), je kartica *stvarna zadeva*, sicer *osebna zadeva*.
2. **Odstranjevanje motečih elementov** (`odstrani_crte`): maska zelenih črt (HSV) in sivih/črnih vodoravnih ter navpičnih črt (morfološko odpiranje z dolgim ozkim jedrom). Modri rokopis se odšteje, da ni zaznan kot črta. Maska se zapolni z algoritmom `cv2.inpaint` (Telea).
3. **Razdelitev na območja** (`izrezi_kartico`):
   - zazna vodoravne črte (prag 180, odpiranje z jedrom široko `širina/10`, črta mora pokriti ≥ 30 % širine), blizke črte združi (razmak ≤ 12 px);
   - če so črte vrstic enakomerno razmaknjene čez celo širino, režemo po njih; sicer vzamemo zgornjo in spodnjo črto tabele in višino enakomerno razdelimo na izbrano število vrstic (privzeto 6);
   - nad tabelo je **glava**, razdeljena na levi del (25 % širine, številka zadeve) in desni del (naslov);
   - če črt ni, se uporabi privzeta meja (55 % višine).
4. **Priprava izrezov:** vrstice se **binarizirajo** (adaptivni Gaussov prag, soseščina 31, odštevanje 10) in shranijo v `binarizirano\vrstica_XX.jpg` (isti slog kot učna množica).
5. **Obrezovanje na besedilo** (`predobdelava.obrezi_na_besedilo`): TrOCR vhod stisne na 384 × 384. Širok izrez s praznim ozadjem (npr. 1100 × 70 px) bi bil po stisku neberljiv, zato se slika obreže na ovojnico črnila (brez pik šuma, dolgih črt in navpičnih črt tabele) z robom 10 px.
6. **Zaznava praznih vrstic** (`je_prazna`): vrstica z manj kot 150 piksli črnila v komponentah, večjih od 60 px, je prazna in jo model preskoči.

**Parametri in njihov namen.**

| Parameter | Vrednost | Namen |
|---|---|---|
| `PRAG_DELEZA` | 0,3 | večji prag: manj lažnih črt, a ne zazna kratkih črt |
| `JEDRO_VODORAVNO_DELEZ` | 30 | krajše jedro zaznava tudi kratke črte, a odstrani tudi črke |
| `ADAPTIVNI_BLOK` / `ADAPTIVNI_C` | 31 / 10 | večja soseščina in manjši C: manj šuma, a tanke črte lahko izginejo |
| `GLAVA_DELITEV` | 0,25 | meja med številko zadeve in naslovom |
| `GLAVA_DELEZ` | 0,55 | rezervna meja glave, če črt ni |
| število vrstic | 6 | nastavi se v aplikaciji; napačno število zamakne vse vrstice |

Natančnejšo meritev vpliva parametrov smo naredili samo pri predobdelavi za Tesseract (poglavje 6.1); pri razrezu je vpliv ocenjen s pregledom izrezov.

**Augmentacija učnih slik** (`augmentiraj`, samo pri učenju): naključna sprememba velikosti (0,85 do 1,15) in razmerja, rahel nagib (±3°), bel rob, debelejše ali tanjše poteze, kontrast, svetlost, zameglitev. Vsaka epoha vidi drugačno različico slike.

---

## 4. Uporabljeni OCR/HTR modeli

### 4.1 Tesseract (tipkano besedilo)
- Slovenski jezikovni model `slv.traineddata` (mapa `tessdata`, `zazeni_vse.bat` ga po potrebi prenese).
- V aplikaciji: **glava** = siva slika, povečava ×2, `--psm 4`; **tipkane vrstice** = `--psm 7`; **tabela** = binarizirana slika, `--psm 6`.
- Nastavitev glave je izbrana s poskusi (poglavje 6.1).

### 4.2 TrOCR (rokopis)
- Model `microsoft/trocr-base-handwritten` (vizualni kodirnik + besedilni dekodirnik, `VisionEncoderDecoderModel`). Slika se stisne na 384 × 384, besedilo se generira z iskanjem v snopu (4 poti), največ 64 žetonov.
- **Brez dodatnega učenja** model izpisuje angleško besedilo, ker ni videl slovenskih arhivskih kartic in oblik zapisa `SK dd/mm`.
- **Dodatno učenje** (`ucenje_trocr.py`): `Seq2SeqTrainer`, bf16 na GPU, vrednotenje po vsaki epohi na validacijski skupini (izguba in CER), po vsaki epohi se shrani model, če je najboljši (po izgubi ali po CER, stikalo `--izbira`). Razlog za lastno shranjevanje: privzeti `load_best_model_at_end` pri uporabljeni različici `transformers` ne naloži vseh uteži.
- Model za uporabo ni na GitHubu (okoli 1,3 GB). Pridobivanje: glej poglavje 9.

### 4.3 Lokalni multimodalni LLM
**Ni uporabljen.** Zato točka o primerjavi celotne, obdelane in segmentirane kartice, zapisu promptov in prepovedi dopolnjevanja iz konteksta ne velja. Omejitev je omenjena v poglavju 8.

---

## 5. Učna množica in eksperimenti

### 5.1 Priprava učne množice
- Kartice so razrezane z `kartica.py` (aplikacija, zavihek *Uporaba*), vrstice so v `rezultati\kartice\<kartica>\binarizirano`.
- Vsaka vrstica je označena v zavihku *Označevanje podatkov*: **pravilni prepis**, **skupina** (`train`, `validation`, `test`, `izključi`), kljukica *preverjen*, opomba. Slika se kopira v `ucenje\slike\uNNNNN.jpg`, zapis gre v `ucenje\evidenca.csv`, ob tem se osvežijo `train.csv`, `validation.csv`, `test.csv`.
- **Pravila prepisovanja:** prepiše se natanko tisto, kar je na sliki (velike in male črke, števke, poševnice, ločila), brez popravljanja nenavadnih zapisov in brez presledka pred `/` (npr. `SK 23/12`). Neberljive, slabo odrezane in prazne vrstice ter vrstice z merilno skalo (`0 1 2 … 9`) so izključene.
- **Delitev po kartici:** vse vrstice iste kartice so v isti skupini. Program `preveri_zbirko.py` preveri, da nobena kartica ni v dveh skupinah in da vse slike obstajajo.

| Skupina | Vrstic | Kartic | Namen |
|---|---|---|---|
| train | 56 | 27 | učenje |
| validation | 12 | 5 | izbira najboljše epohe |
| test | 20 | 10 | samo merjenje CER/WER, model teh kartic nikoli ne vidi |

Od 285 zapisov v evidenci je 88 uporabnih (ostali so izključeni ali brez skupine). Testne kartice: 403.11, 403.13, 403.19, 403.21, 403.23, 403.25, 350.05, 021.05, 021.07 in `Primer kartoteke`.

Referenčni prepisi tipkanega besedila (glava) so v `referenca\tipkano.csv` (11 kartic, 22 izrezov).

### 5.2 Eksperimenti z učenjem TrOCR

| Model | Izhodišče | Učnih vrstic | Epohe | lr | Izbira epohe | Izbrana epoha |
|---|---|---|---|---|---|---|
| `trocr-arhiv-2` | prednaučeni | 22 (8 kartic) | 15 | 3e-5 | eval loss | 8 |
| `trocr-arhiv-3` | prednaučeni | 56 | 15 | 3e-5 | eval loss | 3 |
| `trocr-arhiv-4` | `trocr-arhiv-2` | 56 | 10 | 2e-5 | eval loss | 4 |
| `trocr-arhiv-5` | `trocr-arhiv-2` | 56 | 10 | 2e-5 | eval CER | 5 |
| `trocr-arhiv-6` | prednaučeni | 56 | 15 | 3e-5 | eval CER | 11 |

Vsi modeli: batch 4, obrezovanje na besedilo (`--obrezi`), augmentacija (`--augmentacija`). Potek učenja (train/eval loss in CER po epohah) je v `rezultati\ucenje\<model>.json` (za `trocr-arhiv-2` poročila ni, ker je nastal, preden je bilo dodano).

**Potek učenja `trocr-arhiv-4`** (validacija 12 vrstic):

| Epoha | train loss | eval loss | eval CER |
|---|---|---|---|
| 1 | 0,773 | 0,507 | 0,203 |
| 2 | 0,354 | 0,503 | 0,149 |
| 3 | 0,198 | 0,363 | 0,176 |
| **4** | 0,086 | **0,329** | **0,122** |
| 5 | 0,024 | 0,439 | 0,149 |
| 6 | 0,022 | 0,453 | 0,081 |
| 10 | 0,0003 | 0,529 | 0,149 |

Train loss pada proti nič, eval loss pa po 4. epohi raste: model se prekomerno prilagodi majhni učni množici (prenaučenost). Zato shranjujemo najboljšo epoho, ne zadnje.

**Potek učenja `trocr-arhiv-6`** (učenje iz prednaučenega modela): val CER pade z 0,797 (epoha 1) na 0,135 (epoha 11). Izbira po izgubi (`trocr-arhiv-3`) je izbrala epoho 3, ko model še ni bil naučen (val CER 0,176). Zato je dodan kriterij `--izbira cer`.

---

## 6. Rezultati vrednotenja (CER, WER)

CER in WER = (vsota Levenshteinovih razdalj) / (skupna dolžina referenc), po znakih oziroma po besedah. Vrednosti nad 1 so mogoče (model izpiše več, kot je v referenci).

### 6.1 Tesseract na tipkanem besedilu (glava kartice)
11 kartic, 22 izrezov (levo + desno), 30 kombinacij (5 predobdelav × povečava ×1/×2 × `psm` 4/6/11):

| Predobdelava, povečava, psm | CER | WER |
|---|---|---|
| **siva, ×2, psm 4** | **0,332** | **0,803** |
| otsu, ×2, psm 4 | 0,344 | 0,847 |
| siva, ×1, psm 4 | 0,352 | 0,861 |
| siva, ×2, psm 6 (prva nastavitev v aplikaciji) | 0,393 | 0,978 |
| adaptivni prag, ×2, psm 6 | 0,712 | 1,810 |
| prag 150, ×2, psm 11 (najslabša) | 0,843 | 2,204 |

Po poljih (siva ×2 psm 4): **desno polje (naslov) CER 0,283, WER 0,757; levo polje (številka zadeve) CER 0,805, WER 1,045**.

### 6.2 TrOCR na testni skupini (20 vrstic, 133 znakov, z obrezovanjem)

| Model | CER | WER | Pravilnih vrstic |
|---|---|---|---|
| `trocr-base-handwritten` (prednaučeni) | 3,549 | 2,861 | 0/20 |
| `trocr-arhiv-2` | 0,286 | 0,556 | 5/20 |
| `trocr-arhiv-3` | 0,429 | 0,667 | 3/20 |
| **`trocr-arhiv-4`** | **0,158** | **0,361** | **9/20** |
| `trocr-arhiv-5` | 0,195 | 0,389 | 9/20 |
| `trocr-arhiv-6` | 0,180 | 0,389 | 8/20 |

Končni model je `trocr-arhiv-4`. Prednaučeni model na manjši testni skupini (5 vrstic): CER 2,576 brez obrezovanja in 1,394 z obrezovanjem; na 30 vrsticah 2,926 in 1,473. Obrezovanje torej zmanjša napako prednaučenega modela za približno polovico, vendar je model brez dodatnega učenja neuporaben.

**Pot izboljšanja:** CER 3,549 (prednaučeni) → 0,286 (prvo učenje na 22 vrsticah) → 0,158 (nadaljnje učenje na 56 vrsticah).

---

## 7. Primerjava rezultatov in analiza napak

**Primerjava modelov.**
- Dodatno učenje je odločilno: CER pade s 3,549 na 0,158. Prednaučeni model izpisuje angleške stavke (npr. `the first of the summer …`), ker ne pozna zapisa `SK dd/mm`.
- Nadaljevanje učenja iz `trocr-arhiv-2` (`arhiv-4`: 0,158) je boljše od učenja iz prednaučenega modela (`arhiv-3`: 0,429; `arhiv-6`: 0,180).
- Izbira epohe po CER je pri učenju iz prednaučenega modela popravila rezultat (0,429 → 0,180), pri nadaljevanju iz `arhiv-2` pa ni pomagala (0,195 proti 0,158).
- Razlike med `arhiv-4`, `-5` in `-6` so 3 do 5 znakov od 133, kar je v mejah šuma pri 20 testnih vrsticah.

**Napake `trocr-arhiv-4`.**

| Vrsta napake | Primeri (pravilno → prebrano) |
|---|---|
| Zamenjava števk | `1/7` → `11/7`, `14/9` → `19/P`, `14/1` → `11/1`, `12/3` → `2/3`, `18/3` → `13/3` |
| Pika ↔ poševnica | `12.3.` → `12/3`, `25.4.` → `25.1` |
| Manjkajoča končna pika | `SK 27.5.` → `SK 27.5` |
| Napačna kratica | `aa 28/9` → `Reš 11/10` (v vseh novejših modelih), `1993` → `1992`/`1991` |
| Nedosledni prepisi v zbirki | `Sk 2/2` (prepis) proti `SK 21/2` (izpis) |

Napake so pretežno pri **števkah in ločilih**, kar je pričakovano: tipkane kratice se pojavljajo pogosto, števke pa so v učni množici različne in redke. Če več modelov neodvisno prebere isto in se razlikuje od prepisa, je smiselno ponovno preveriti prepis (pri `u00231`, `u00194`).

**Napake Tesseracta.**
- Glavni vzrok so izrezi, ne OCR: na izrezih glave ostanejo ostanki merilne skale (`V V V 0 1 2 … 9`), rokopisni pripisi (`SK 7`) in madeži, ki jih Tesseract prebere kot besedilo.
- Levo polje je majhen ozek stolpec: `403` → `Ho3`, `350` → `320`, `350 4/87` ni prebrano.
- Čiste naslove (5 od 11) prebere skoraj brez napake.
- Adaptivni prag je najslabši, ker uniči tanke tipkane črke.

---

## 8. Kritična ocena, omejitve in možnosti izboljšav

**Kaj deluje.** Celotna veriga (izbira kartice, razrez, Tesseract in TrOCR, popravki, CER/WER, JSON) deluje, učenje je ponovljivo, testna skupina je ločena po karticah.

**Omejitve.**
1. **Majhna učna in testna množica.** Učenje: 56 vrstic; test: 20 vrstic (133 znakov). Razlike pod približno 0,03 CER niso zanesljive.
2. **Optimistična ocena.** Končni model je izbran izmed več modelov na isti testni skupini, zato je ocena nekoliko prelepa. Validacija ima samo 12 vrstic, zato je izbira epohe nezanesljiva.
3. **Napake razreza.** Fiksno število vrstic (6): drugačna kartica zamakne vse vrstice. Pas z merilno skalo se včasih zaznava kot vrstica. Serija 402 se ne razreže. Prazne vrstice in vrstice s samimi črtami `je_prazna` včasih napačno razvrsti.
4. **Prepisi je delal en človek**, nekateri zapisi so dvomljivi. Napaka v prepisu enako kvari učenje in meritev.
5. **Šibka zmogljivost na števkah.** CER 0,158 ni dovolj za samodejno vpisovanje v arhiv; rezultat je uporaben kot predlog, ki ga človek potrdi.
6. **Tesseract ocenjen samo na glavi** (22 izrezov), vrstice niso ovrednotene.
7. **Lokalni LLM ni preizkušen**, zato ni primerjave z namensko rešitvijo.
8. **Vse kartice izvirajo iz podobnih serij** in podobnih pisav; na drugačnih serijah in rokopisih bo napaka verjetno večja.

**Možnosti izboljšav.**
- Več označenih vrstic, predvsem s števkami; kartic iz različnih serij in različnih pisav.
- Preverjanje po karticah (križna validacija po karticah) namesto ene majhne validacijske skupine.
- Zaznava merilne skale in samodejno ugotavljanje števila vrstic (iz črt tabele).
- Za glavo: pred Tesseractom odstraniti skalo in rokopis; za levo polje omejiti znake (`tessedit_char_whitelist`) in uporabiti `psm 7`.
- Za rokopis: pravilni zapis oblike `kratica dd/mm` kot popravek po prepoznavi (regularni izraz, slovar kratic `SK`, `aa`, `Reš`, `Dalje`).
- Večji model (TrOCR large) ali dodatna augmentacija števk.
- Primerjava z lokalnim multimodalnim LLM po zahtevah naloge (celotna, obdelana in segmentirana kartica; vsi prompti zapisani; prepoved dopolnjevanja iz konteksta).

---

## 9. Kratka navodila za uporabo in ponovitev

**Zagon aplikacije.** Odpri `csharp\ArhivskeKartice.sln` v Visual Studiu (.NET 8) in pritisni F5, ali zaženi `csharp\zazeni.bat`. Mapa `seminarska` mora ostati cela. Potrebuješ okolje `.venv`, Tesseract in model. Podrobna navodila: [APLIKACIJA.md](APLIKACIJA.md).

**Namestitev Pythona.**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U huggingface_hub transformers torch pillow pandas accelerate jiwer pytesseract opencv-python
python python\prenesi_model.py
```
Za grafične kartice RTX 50xx: `python -m pip install torch --index-url https://download.pytorch.org/whl/cu128`.

**Pridobitev modelov.** `python\prenesi_model.py` prenese prednaučeni `trocr-base-handwritten` v `modeli\`. Dodatno učeni modeli niso na GitHubu zaradi velikosti (okoli 1,3 GB). Nastanejo z učenjem:
```powershell
# Model brez odvisnosti od starejših modelov (CER 0,180 na testni skupini):
python python\ucenje_trocr.py --epohe 15 --batch 4 --lr 3e-5 --obrezi --augmentacija --izbira cer
```
`trocr-arhiv-4` je nastal v dveh korakih: najprej `trocr-arhiv-2` na 22 vrsticah (osem najstarejših kartic: 021.01, 021.03, 350.03, 403.01, 403.05, 403.07, 403.09, 403.17), nato nadaljevanje (`--model modeli\trocr-arhiv-2 --epohe 10 --lr 2e-5`) na 56 vrsticah. Ker se je učna množica med delom povečala, natančnega `trocr-arhiv-2` ni mogoče ponoviti z današnjimi CSV-ji; zgornji ukaz je ponovljiva alternativa.

**Ponovitev meritev.**
```powershell
python python\preveri_zbirko.py --ustvari-csv
python python\test_trocr.py --modeli modeli\trocr-base-handwritten modeli\trocr-arhiv-4 --obrezi
python python\tesseract_poskusi.py --karte primeri
python python\povzetek.py
```
Rezultati se zapišejo v `rezultati\` (`trocr\`, `tesseract\`, `ucenje\`, `povzetek.md`).

**Vsebina repozitorija.**

| Zahteva naloge | Kje |
|---|---|
| Izvorna koda C# | `csharp\` |
| Izvorna koda Python | `python\` |
| Modeli ali navodila za pridobitev | poglavje 9, `python\prenesi_model.py` |
| Lastna učna množica s prepisi | `ucenje\` (slike v `ucenje\slike`, prepisi v `evidenca.csv`, `train.csv`, `validation.csv`, `test.csv`) |
| Rezultati prepoznave v JSON | `rezultati\` (`trocr\`, `tesseract\`, `kartice\<kartica>\rezultat_*.json`) |
| Referenčni prepisi testnih kartic | `ucenje\test.csv` (rokopis), `referenca\tipkano.csv` (tipkano) |
| Dokumentacija | ta datoteka |
