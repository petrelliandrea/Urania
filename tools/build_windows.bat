@echo off
rem Costruisce la cartella dist\Urania con Urania.exe (serve PyInstaller nell'ambiente .venv).
rem Uso: doppio clic, oppure  tools\build_windows.bat  dalla cartella del progetto.
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe (
    echo Ambiente Python non trovato: avvia prima avvia_windows.bat
    pause
    exit /b 1
)
.venv\Scripts\python -m pip install -q pyinstaller || goto :errore
.venv\Scripts\python tools\make_icons.py || goto :errore
.venv\Scripts\python -m PyInstaller --noconfirm --clean --windowed --name Urania ^
    --icon urania\data\branding\urania.ico ^
    --add-data "urania\data;urania\data" ^
    --collect-all swisseph ^
    --collect-data tzdata ^
    --exclude-module tkinter ^
    avvio_urania.py || goto :errore
echo.
echo Controllo del pacchetto...
dist\Urania\Urania.exe --autotest "%CD%\dist\controllo.txt"
type dist\controllo.txt
echo.
echo Cartella pronta: %CD%\dist\Urania
exit /b 0
:errore
echo Costruzione non riuscita.
pause
exit /b 1
