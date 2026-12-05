"""Genera i file del logo e della schermata di avvio in urania/data/branding.

Uso:  python tools/make_icons.py
Servono per impacchettare l'applicazione (icona di Urania.app o dell'eseguibile);
il programma in esecuzione disegna il logo da se' e non dipende da questi file.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QGuiApplication  # noqa: E402

from urania.logo import logo_pixmap, splash_pixmap  # noqa: E402

app = QGuiApplication([])
out = Path(__file__).resolve().parent.parent / "urania" / "data" / "branding"
out.mkdir(parents=True, exist_ok=True)
logo_pixmap(1024).save(str(out / "urania_1024.png"))
logo_pixmap(256).save(str(out / "urania_256.png"))
splash_pixmap().save(str(out / "splash.png"))
for name, fmt, size in (("urania.ico", "ICO", 256), ("urania.icns", "ICNS", 512)):
    ok = logo_pixmap(size).save(str(out / name), fmt)
    print(name, "creato" if ok else "NON creato (formato non disponibile in questa installazione)")
print("File in", out)
