"""Crea dist/Urania-<versione>-sorgenti.zip: i sorgenti da dare insieme al programma
(lo chiede la licenza AGPL di Swiss Ephemeris).

  python tools/make_source_zip.py

Restano fuori l'ambiente Python, i prodotti della costruzione, i bozzetti e la cartella
dei test, che contiene dati di nascita di persone reali.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r'__version__ = "(.+?)"', (ROOT / "urania" / "__init__.py").read_text()).group(1)
OUT = ROOT / "dist" / f"Urania-{VERSION}-sorgenti.zip"
KEEP = ["LICENSE", "README.md", "requirements.txt", "Urania.spec", "avvio_urania.py",
        "avvia_mac.command", "avvia_windows.bat", "dist/Urania.iss", "docs", "tools", "urania"]

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for name in KEEP:
        top = ROOT / name
        for f in sorted(top.rglob("*")) if top.is_dir() else [top]:
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, Path("Urania-" + VERSION) / f.relative_to(ROOT))
    count = len(z.namelist())
assert count > 30 and any(n.endswith("licenze/LEGGIMI.txt") for n in zipfile.ZipFile(OUT).namelist())
print(f"{OUT}: {count} file, {OUT.stat().st_size // 1024} KB")
