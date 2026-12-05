@echo off
rem Avvia Urania su Windows. Al primo avvio crea l'ambiente Python.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    python -m venv .venv || goto :errore
    .venv\Scripts\python -m pip install -r requirements.txt || goto :errore
)
start "" .venv\Scripts\pythonw -m urania
exit /b 0
:errore
echo Preparazione dell'ambiente non riuscita.
pause
