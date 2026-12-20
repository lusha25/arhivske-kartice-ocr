# Povzetek rezultatov

## TrOCR (rokopis): CER in WER na izbrani skupini

| datoteka | model | skupina | obrezi | CER | WER | primerov | napačnih |
| --- | --- | --- | --- | --- | --- | --- | --- |
| test_arhiv2_obrezi.json | trocr-arhiv-2 | test | ? | 0.212 | 0.556 | 5 | 4 |
| test_base_brez_obrezi.json | trocr-base-handwritten | test | ne | 2.576 | 2.111 | 5 | 5 |
| test_base_obrezi.json | trocr-base-handwritten | test | ? | 1.394 | 1.778 | 5 | 5 |
| vrednotenje_test_obrezi.json | trocr-arhiv-2 | test | da | 0.286 | 0.556 | 20 | 15 |
| vrednotenje_test_obrezi.json | trocr-arhiv-4 | test | da | 0.158 | 0.361 | 20 | 11 |
| vrednotenje_test_obrezi.json | trocr-arhiv-5 | test | da | 0.195 | 0.389 | 20 | 11 |
| vrednotenje_test_obrezi.json | trocr-arhiv-6 | test | da | 0.180 | 0.389 | 20 | 12 |
| vrednotenje_vse.json | trocr-base-handwritten | vse | ? | 2.926 | 2.891 | 30 | 30 |
| vrednotenje_vse_obrezi.json | trocr-base-handwritten | vse | ? | 1.473 | 1.655 | 30 | 30 |


## Tesseract (tipkano besedilo): najboljše in najslabše nastavitve

| predobdelava | povečava | psm | CER | WER | izrezov |
| --- | --- | --- | --- | --- | --- |
| siva | 2 | 4 | 0.3323 | 0.8029 | 22 |
| otsu | 2 | 4 | 0.3441 | 0.8467 | 22 |
| siva | 1 | 4 | 0.3517 | 0.8613 | 22 |
| siva | 2 | 11 | 0.356 | 0.8613 | 22 |
| otsu | 2 | 11 | 0.356 | 0.8759 | 22 |
| prag150 | 2 | 6 | 0.7195 | 1.6715 | 22 |
| prag150 | 2 | 4 | 0.7972 | 1.9489 | 22 |
| prag150 | 2 | 11 | 0.8425 | 2.2044 | 22 |


## Učenje modelov

| model | začetni | epohe | batch | lr | obrezi | augmentacija | najboljša epoha | eval loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| trocr-arhiv-3 | trocr-base-handwritten | 15 | 4 | 3e-05 | da | da | 3 | 0.4252 |
| trocr-arhiv-4 | trocr-arhiv-2 | 10 | 4 | 2e-05 | da | da | 4 | 0.3290 |
| trocr-arhiv-5 | trocr-arhiv-2 | 10 | 4 | 2e-05 | da | da | 5 | 0.4571 |
| trocr-arhiv-6 | trocr-base-handwritten | 15 | 4 | 3e-05 | da | da | 11 | 0.4912 |
