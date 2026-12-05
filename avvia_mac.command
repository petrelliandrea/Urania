#!/bin/bash
# Avvia Urania su macOS. Al primo avvio crea l'ambiente Python e installa le librerie.
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
    if ! command -v python3 >/dev/null; then
        echo "Python 3 non trovato. Installalo da https://www.python.org/downloads/ e riprova."
        read -r -p "Premi Invio per chiudere."
        exit 1
    fi
    echo "Primo avvio: preparo l'ambiente (serve la connessione a Internet)..."
    rm -rf .venv
    python3 -m venv .venv || exit 1
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt || {
        echo "Installazione delle librerie non riuscita."
        read -r -p "Premi Invio per chiudere."
        exit 1
    }
fi
exec .venv/bin/python -m urania
