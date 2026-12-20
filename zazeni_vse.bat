@echo off
rem Pozene vse meritve po vrsti in zapise rezultate v mapo rezultati\
rem Dvoklik na datoteko ali v PowerShellu: .\zazeni_vse.bat
cd /d "%~dp0"
set PYTHONUTF8=1
set PY=.venv\Scripts\python.exe
rem Mapa s slikami CELIH kartic za poskuse s Tesseractom (po potrebi spremeni):
set KARTE=primeri
rem Ucen model za primerjavo (po potrebi spremeni):
set MODEL=modeli\trocr-arhiv-2

if not exist %PY% (
    echo Ne najdem .venv. V mapi seminarska zazeni: python -m venv .venv
    pause
    exit /b 1
)

echo.
echo === 0. Namestitev knjiznic v .venv (ob prvem zagonu traja nekaj minut) ===
%PY% -m pip install -q pandas accelerate jiwer pytesseract opencv-python numpy pillow huggingface_hub transformers
%PY% -c "import torch" 2>nul || %PY% -m pip install torch --index-url https://download.pytorch.org/whl/cu128

echo.
echo === 0b. Slovenski jezikovni podatki za Tesseract (tessdata\slv.traineddata) ===
if not exist tessdata mkdir tessdata
if not exist tessdata\slv.traineddata (
    powershell -NoProfile -Command "Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/tesseract-ocr/tessdata_fast/raw/main/slv.traineddata' -OutFile 'tessdata\slv.traineddata'"
)
if exist tessdata\slv.traineddata (echo slv.traineddata je v mapi tessdata) else (echo OPOZORILO: slv.traineddata ni bil prenesen)

echo.
echo === 1. Preverjanje ucne zbirke (+ train/validation/test.csv) ===
%PY% python\preveri_zbirko.py --ustvari-csv

echo.
echo === 2. TrOCR: prednaucen model, test skupina, brez obrezovanja ===
%PY% python\test_trocr.py --skupina test --modeli modeli\trocr-base-handwritten --izhod rezultati\trocr\test_base_brez_obrezi.json

echo.
echo === 3. TrOCR: prednaucen in ucen model, test skupina, z obrezovanjem ===
%PY% python\test_trocr.py --skupina test --modeli modeli\trocr-base-handwritten %MODEL% --obrezi

echo.
echo === 4. Tesseract: poskusi predobdelav (tipkano besedilo) ===
if not exist referenca\tipkano.csv (
    %PY% python\tesseract_poskusi.py --pripravi --karte "%KARTE%"
    echo Odpri referenca\tipkano.csv, popravi stolpec besedilo in znova zazeni ta program.
) else (
    %PY% python\tesseract_poskusi.py --karte "%KARTE%"
)

echo.
echo === 5. Povzetek ===
%PY% python\povzetek.py
echo.
echo Rezultati so v mapi rezultati\  (povzetek: rezultati\povzetek.md)
pause
