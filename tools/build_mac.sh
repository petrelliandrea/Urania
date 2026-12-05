#!/bin/bash
# Costruisce Urania.app e Urania.dmg su macOS.
#
# Uso, dal Terminale, nella cartella del progetto:
#     bash tools/build_mac.sh
# Serve Python 3.11 o successivo (https://www.python.org/downloads/) e la
# connessione a Internet la prima volta. Il risultato e' dist/Urania.dmg.
#
# Provato sui Mac di GitHub Actions (Apple Silicon e Intel), non su un Mac di casa.
set -e
cd "$(dirname "$0")/.."

if [ ! -x .venv/bin/python ]; then
    echo "Preparo l'ambiente Python..."
    rm -rf .venv
    python3 -m venv .venv
fi
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r requirements.txt pyinstaller

echo "Genero le icone..."
.venv/bin/python tools/make_icons.py

echo "Costruisco Urania.app..."
rm -rf build dist/Urania dist/Urania.app dist/Urania.dmg
.venv/bin/python -m PyInstaller --noconfirm --clean --windowed --name Urania \
    --icon urania/data/branding/urania.icns \
    --osx-bundle-identifier it.urania.app \
    --add-data "urania/data:urania/data" \
    --collect-all swisseph \
    --collect-data tzdata \
    --exclude-module tkinter \
    avvio_urania.py

echo "Controllo il pacchetto..."
dist/Urania.app/Contents/MacOS/Urania --autotest "$PWD/dist/controllo.txt" || true
cat dist/controllo.txt

echo "Creo il dmg..."
STAGE="$(mktemp -d)"
cp -R dist/Urania.app "$STAGE/"
ln -s /Applications "$STAGE/Applicazioni"
# Sui Mac di GitHub hdiutil ogni tanto fallisce con "Resource busy": si riprova.
for tentativo in 1 2 3 4 5; do
    hdiutil create -volname "Urania" -srcfolder "$STAGE" -ov -format UDZO dist/Urania.dmg && break
    [ "$tentativo" = 5 ] && exit 1
    echo "Disco occupato, riprovo tra 10 secondi..."
    sleep 10
done
rm -rf "$STAGE"

echo
echo "Fatto: $PWD/dist/Urania.dmg"
echo "Per installare: apri il dmg e trascina Urania sulla cartella Applicazioni."
echo "Al primo avvio macOS avvisa che l'app non e' firmata: clic destro su Urania > Apri > Apri."
