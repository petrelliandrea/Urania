"""Ricerca nell'archivio localita' (urania/data/geo.db, dati GeoNames)."""
from __future__ import annotations

import re
import sqlite3
import unicodedata
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
GEO_DB = DATA_DIR / "geo.db"

_con: sqlite3.Connection | None = None


def fold(text: str) -> str:
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c)).upper()
    return re.sub(r"[^A-Z0-9]+", " ", t).strip()


def available() -> bool:
    return GEO_DB.exists()


def _connect() -> sqlite3.Connection:
    global _con
    if _con is None:
        _con = sqlite3.connect(f"file:{GEO_DB.as_posix()}?mode=ro", uri=True)
        _con.row_factory = sqlite3.Row
    return _con


@lru_cache(maxsize=256)
def tz_at(lat: float, lon: float) -> str:
    """Fuso orario della localita' in archivio piu' vicina alle coordinate."""
    if not available():
        return ""
    for box in (0.3, 1.5, 6.0):
        row = _connect().execute(
            "SELECT tz FROM places WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ? "
            "ORDER BY (lat - ?) * (lat - ?) + (lon - ?) * (lon - ?) LIMIT 1",
            (lat - box, lat + box, lon - box, lon + box, lat, lat, lon, lon)).fetchone()
        if row:
            return row["tz"]
    return ""


@lru_cache(maxsize=4)
def city_points(min_pop: int = 30000) -> list[tuple[float, float]]:
    """(latitudine, longitudine) delle citta' maggiori: disegnano i continenti."""
    if not available():
        return []
    return [(r[0], r[1]) for r in _connect().execute(
        "SELECT lat, lon FROM places WHERE pop >= ?", (min_pop,))]


def search(query: str, limit: int = 40) -> list[dict]:
    """Localita' il cui nome inizia con il testo dato, le piu' popolose per prime."""
    q = fold(query)
    if len(q) < 2 or not available():
        return []
    _con = _connect()
    rows = _con.execute(
        "SELECT p.*, MAX(a.s = ? AND a.main AND p.pop >= 1000) AS exact, "
        "MAX(a.main) AS main FROM alt a JOIN places p ON p.id = a.id "
        "WHERE a.s >= ? AND a.s < ? GROUP BY p.id "
        "ORDER BY exact DESC, p.pop * (CASE WHEN main THEN 1.0 ELSE 0.2 END) DESC "
        "LIMIT ?", (q, q, q + "~", limit))
    out = []
    for r in rows:
        name = r["name"] + (f" ({r['admin']})" if r["admin"] else "")
        out.append(dict(name=name, country=r["country"], lat=r["lat"], lon=r["lon"],
                        tz_name=r["tz"], label=f"{name} — {r['country']}"))
    return out
