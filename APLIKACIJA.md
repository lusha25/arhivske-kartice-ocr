# Navodila za WPF aplikacijo »Arhivske kartice«

Aplikacija ima dva zavihka:

1. **Uporaba: razrez in prepoznava kartice**: obdela sliko kartice in prikaže prepoznano besedilo.
2. **Označevanje podatkov (učna množica)**: orodje za pripravo učne, validacijske in testne množice za TrOCR.

## Zagon
- Odpri `csharp\ArhivskeKartice.sln` v Visual Studiu (.NET 8 ali novejši SDK) in pritisni F5, ali zaženi `csharp\zazeni.bat`.
- Mapa `seminarska` mora ostati cela: aplikacija v njej poišče `python\obdelaj.py`, `.venv`, `modeli` in `ucenje`.
- Potrebuješ nameščen Python z okoljem `.venv` (glej `README.md`), Tesseract s slovenščino (`tessdata\slv.traineddata`) in vsaj en model v `modeli\`.

## Zavihek 1: Uporaba (razrez in prepoznava)

Postopek: izbereš sliko, izbereš model, klikneš **Obdelaj izbrano sliko**, po potrebi popraviš besedilo, klikneš **Izračunaj CER/WER** in **Shrani JSON**.

| Element | Kaj naredi |
|---|---|
| **Izberi mapo s slikami…** | Izbereš mapo. Slike v njej se pokažejo v seznamu levo z miniaturami. |
| **Izberi sliko…** | Izbereš eno sliko. Aplikacija pokaže njeno mapo in jo izbere v seznamu. |
| **Model** | Model TrOCR iz mape `modeli`. Privzet je model z najvišjo številko `trocr-arhiv-N`, ki ni nujno najboljši. Pri testiranju izberi model ročno. |
| **Obreži vrstice na besedilo** | Pred prepoznavo odreže prazen rob vrstice. Vklopljeno mora biti za modele, učene z `--obrezi` (npr. `trocr-arhiv-2`). |
| **Število vrstic** | Število vrstic tabele, ki jih razreže (privzeto 6). |
| **Obdelaj izbrano sliko** | Zažene `python\obdelaj.py`. Ta določi vrsto zadeve, razreže glavo in vrstice, Tesseract prebere glavo (levi in desni del) in tipkane vrstice, TrOCR prebere rokopis vrstic. Prazne vrstice se preskočijo. |
| **Shrani JSON** | Zapiše `rezultati\kartice\<kartica>\rezultat_potrjen.json` z besedili iz polj (z ročnimi popravki) in, če je izračunana, z oceno. |
| **Izračunaj CER/WER** | Pravilno besedilo je tisto v poljih (po tvojih popravkih). Primerja ga z izvirnim izpisom modela: TrOCR za vrstice, Tesseract za glavo. Izpiše CER in WER ter ju shrani v polje `ocena` v JSON. Če besedila ne popraviš, je napaka 0 % in številka ni pomembna. |
| **Odpri mapo izsekov** | Odpre mapo `rezultati\kartice\<kartica>` z izrezi (`glava.jpg`, `glavaLevo.jpg`, `glavaDesno.jpg`, `tabela.jpg`, `vrstice\`, `binarizirano\`) in JSON-i. |

Rezultatna polja:
- **Glava (Tesseract), Levi del:** ozek stolpec levo (številka zadeve, npr. `44 1/86`). Izpolni se sam, popravi samo napake.
- **Glava (Tesseract), Desni del:** naslov zadeve. Izpolni se sam, popravi samo napake.
- **Vrstice tabele:** v vsaki vrstici je slika, polje s prepisom TrOCR (rokopis) in pod njim besedilo Tesseracta (tipkano). Besedilo lahko popraviš.
- **Ocena:** rezultat CER/WER po kliku na gumb.
- Rdeča opozorila: npr. Tesseract ni nameščen ali slovenščina manjka.

Za obdelavo izberi izvirno sliko kartice (npr. `primeri\Primer kartoteke.jpg`), **ne** izrezov iz `rezultati\kartice\...`, ker so to že razrezani deli.

### Izhod (JSON)
`rezultat_potrjen.json` vsebuje med drugim: vrsto zadeve, `glava.levo`, `glava.desno`, seznam `vrstice` (številka, prazna, besedilo TrOCR, `tesseract`, pot do slike), ime uporabljenega `modela` in po potrebi `ocena` (`vrsticRokopis`, `cerRokopis`, `werRokopis`, `cerGlava`, `werGlava`).

## Zavihek 2: Označevanje podatkov (učna množica)

Namen: ustvariti `ucenje\evidenca.csv` in datoteke `train.csv`, `validation.csv`, `test.csv`, iz katerih se TrOCR uči in testira.

| Element | Kaj naredi |
|---|---|
| **Izberi začetno mapo…** | Izbereš mapo (običajno `rezultati\kartice`). Aplikacija poišče vse podmape `binarizirano` (ali `vrstice`) in njihove slike. |
| **Osveži** | Znova prebere mapo. |
| **Podmape** | Katere izreze označuješ (privzeto `binarizirano`, iste slike kot jih dobi TrOCR). |
| **Samo neoznačene** | Skrije vrstice, ki so že v evidenci. |
| **Seznam levo** | Vse najdene vrstice (»Slika X od N«). Klik skoči nanjo. |
| **Evidenca (levo spodaj)** | Število vrstic in kartic po skupinah (train, validation, test) in cilj (vsaj 150 vrstic, od tega 20 ali več testnih iz kartic, ki jih model ni videl). |
| **Velika slika** | Trenutna vrstica. |
| **Pravilni prepis** | Natanko tisto, kar je na sliki, tudi napake. Brez presledka pred `/` (npr. `SK 23/12`). Aplikacija opozori na presledek ob poševnici. |
| **Skupina** | `train` (učenje), `validation` (izbira najboljše epohe), `test` (samo merjenje CER/WER), `izključi` (prazna ali neberljiva vrstica), `Ni določeno` (ne gre v učenje). |
| **Prepis je preverjen** | Obkljukaj, ko si prepis primerjal s sliko. |
| **Opombe** | Prosto besedilo, ne vpliva na učenje. |
| **Nazaj** | Prejšnja vrstica. |
| **Shrani in naprej (Enter)** | Zapiše vrstico in skoči na naslednjo. Slika se kopira v `ucenje\slike\uNNNNN.jpg`, zapis gre v `evidenca.csv`, osvežijo se `train.csv`, `validation.csv`, `test.csv`. Pri `izključi` se stara kopija slike izbriše. |
| **Odpri mapo ucenje** | Odpre mapo `ucenje`. |

Pravila:
- Vse vrstice iste kartice morajo biti v isti skupini. Aplikacija opozori, če je ista kartica v dveh skupinah.
- Testna skupina mora vsebovati kartice, ki jih model med učenjem ni videl.
- Datoteke CSV so v UTF-8 z BOM, ločilo je `;`.

## Kako delo poteka od začetka do konca
1. Obdelaj kartice v zavihku Uporaba (vrstice se izrežejo v `rezultati\kartice\<kartica>\binarizirano`).
2. Označi vrstice v zavihku Označevanje.
3. `python python\preveri_zbirko.py --ustvari-csv`
4. `python python\ucenje_trocr.py --epohe 15 --batch 4 --lr 3e-5 --obrezi --augmentacija`: nastane novi `modeli\trocr-arhiv-N`.
5. `python python\test_trocr.py --modeli modeli\trocr-base-handwritten modeli\trocr-arhiv-N --obrezi`: CER/WER na testni skupini.
6. Novi model izberi v spustnem seznamu zavihka Uporaba in preizkusi na novi kartici.

Nove modele ustvari samo učenje (korak 4). Testiranje modelov ne ustvari.

## Znane omejitve
- Prepoznava števk in poševnice v rokopisu je zaenkrat šibka (majhna učna množica).
- Tesseract je ocenjen samo na glavi 11 kartic (22 izrezov, CER 0,332); vrstice tabele niso ovrednotene. Levo polje glave (številka zadeve) je slabo prebrano.
- Razrez kartice je preizkušen na omejenem številu kartic; pri drugačnem skeniranju lahko zgreši število vrstic (nastavi polje »Število vrstic«).
