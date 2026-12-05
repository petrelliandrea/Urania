"""Archivio dati su SQLite (un solo file, piu' archivi al suo interno)."""
from __future__ import annotations

import os
import sqlite3
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

from .explorer_import import ExplorerRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS archives (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY,
    archive_id INTEGER NOT NULL REFERENCES archives(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    year INTEGER, month INTEGER, day INTEGER, hour INTEGER, minute INTEGER,
    utc_offset REAL NOT NULL DEFAULT 0,
    tz_name TEXT NOT NULL DEFAULT '',
    calendar TEXT NOT NULL DEFAULT 'GR',
    lat REAL, lon REAL,
    place TEXT NOT NULL DEFAULT '', country TEXT NOT NULL DEFAULT '',
    activity TEXT NOT NULL DEFAULT '', classification TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS subjects_name ON subjects(archive_id, name COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS places (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, country TEXT NOT NULL DEFAULT '',
    lat REAL NOT NULL, lon REAL NOT NULL, tz_name TEXT NOT NULL DEFAULT '',
    UNIQUE(name, country));
"""


@dataclass
class Subject:
    name: str = ""
    year: int = 2000
    month: int = 1
    day: int = 1
    hour: int = 12
    minute: int = 0
    utc_offset: float = 1.0
    tz_name: str = "Europe/Rome"
    calendar: str = "GR"
    lat: float = 41.9
    lon: float = 12.4833
    place: str = ""
    country: str = ""
    activity: str = ""
    classification: str = ""
    notes: str = ""
    id: int | None = None
    archive_id: int | None = None
    # solo per i temi derivati (rivoluzioni): non vengono salvati in archivio
    kind: str = "TEMA DI NASCITA"
    jd: float | None = None          # istante esatto, quando noto al secondo
    pair: tuple | None = None        # (soggetto A, soggetto B, metodo) per i temi integrati
    harmonic: tuple | None = None    # (soggetto di base, numero di armonica)
    radix: "Subject | None" = None   # per le rivoluzioni: il tema di nascita (radix)

    def date_text(self) -> str:
        return f"{self.day:02d}/{self.month:02d}/{self.year:04d} {self.hour:02d}:{self.minute:02d}"

    def offset_text(self) -> str:
        sign = "+" if self.utc_offset >= 0 else "-"
        m = round(abs(self.utc_offset) * 60)
        return f"UTC{sign}{m // 60}" + (f":{m % 60:02d}" if m % 60 else "")

    def coords_text(self) -> str:
        def dm(v, pos, neg, width):
            m = round(abs(v) * 60)
            return f"{m // 60:0{width}d}{pos if v >= 0 else neg}{m % 60:02d}"
        return f"{dm(self.lat, 'N', 'S', 2)} {dm(self.lon, 'E', 'W', 3)}"


FIELDS = ["name", "year", "month", "day", "hour", "minute", "utc_offset", "tz_name",
          "calendar", "lat", "lon", "place", "country", "activity", "classification",
          "notes"]


def default_db_path() -> Path:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    folder = base / "Urania"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "urania.db"


class Database:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else default_db_path()
        self.con = sqlite3.connect(self.path)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript(SCHEMA)
        if not self.archives():
            self.create_archive("BASE")

    def reopen(self) -> None:
        """Riapre il file dell'archivio (dopo il ripristino di una copia)."""
        self.con.close()
        self.con = sqlite3.connect(self.path)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript(SCHEMA)

    # --- archivi ---------------------------------------------------------
    def archives(self) -> list[tuple[int, str, int]]:
        rows = self.con.execute(
            "SELECT a.id, a.name, COUNT(s.id) FROM archives a "
            "LEFT JOIN subjects s ON s.archive_id = a.id GROUP BY a.id ORDER BY a.name")
        return [tuple(r) for r in rows]

    def create_archive(self, name: str) -> int:
        name = name.strip().upper()
        row = self.con.execute("SELECT id FROM archives WHERE name = ?", (name,)).fetchone()
        if row:
            return row[0]
        cur = self.con.execute("INSERT INTO archives(name) VALUES (?)", (name,))
        self.con.commit()
        return cur.lastrowid

    def delete_archive(self, archive_id: int) -> None:
        self.con.execute("DELETE FROM archives WHERE id = ?", (archive_id,))
        self.con.commit()

    # --- soggetti --------------------------------------------------------
    def subjects(self, archive_id: int, search: str = "") -> list[Subject]:
        rows = self.con.execute(
            "SELECT * FROM subjects WHERE archive_id = ? AND name LIKE ? "
            "ORDER BY name COLLATE NOCASE", (archive_id, f"%{search.strip()}%"))
        return [Subject(**dict(r)) for r in rows]   # kind e jd restano ai valori base

    def save_subject(self, s: Subject, commit: bool = True) -> int:
        vals = [getattr(s, f) for f in FIELDS]
        if s.id is None:
            cur = self.con.execute(
                f"INSERT INTO subjects(archive_id, {', '.join(FIELDS)}) "
                f"VALUES (?, {', '.join('?' * len(FIELDS))})", [s.archive_id] + vals)
            s.id = cur.lastrowid
        else:
            self.con.execute(
                f"UPDATE subjects SET archive_id = ?, {', '.join(f + ' = ?' for f in FIELDS)} "
                "WHERE id = ?", [s.archive_id] + vals + [s.id])
        if s.place:
            self.con.execute(
                "INSERT OR IGNORE INTO places(name, country, lat, lon, tz_name) "
                "VALUES (?, ?, ?, ?, ?)", (s.place, s.country, s.lat, s.lon, s.tz_name))
        if commit:
            self.con.commit()
        return s.id

    def delete_subject(self, subject_id: int) -> None:
        self.con.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
        self.con.commit()

    def copy_subject(self, s: Subject, archive_id: int) -> int:
        """Copia il soggetto in un altro archivio (l'originale resta dov'e')."""
        c = Subject(**{f: getattr(s, f) for f in FIELDS}, archive_id=archive_id)
        return self.save_subject(c)

    def merge_archive(self, source_id: int, dest_id: int) -> int:
        """Fusione: copia in `dest` i soggetti di `source` non gia' presenti."""
        key = lambda s: (s.name, s.year, s.month, s.day, s.hour, s.minute)
        have = {key(s) for s in self.subjects(dest_id)}
        n = 0
        for s in self.subjects(source_id):
            if key(s) not in have:
                c = Subject(**{f: getattr(s, f) for f in FIELDS}, archive_id=dest_id)
                self.save_subject(c, commit=False)
                n += 1
        self.con.commit()
        return n

    # --- localita' -------------------------------------------------------
    def add_place(self, name: str, country: str, lat: float, lon: float, tz_name: str) -> None:
        self.con.execute("INSERT OR REPLACE INTO places(name, country, lat, lon, tz_name) "
                         "VALUES (?, ?, ?, ?, ?)", (name, country, lat, lon, tz_name))
        self.con.commit()

    def delete_place(self, place_id: int) -> None:
        self.con.execute("DELETE FROM places WHERE id = ?", (place_id,))
        self.con.commit()

    def places(self) -> list[sqlite3.Row]:
        return list(self.con.execute("SELECT * FROM places ORDER BY name COLLATE NOCASE"))

    # --- importazione da Explorer ---------------------------------------
    def import_explorer(self, archive_name: str, records: list[ExplorerRecord]) -> int:
        """Importa i record saltando quelli gia' presenti (stesso nome e data)."""
        aid = self.create_archive(archive_name)
        existing = {(r["name"], r["year"], r["month"], r["day"], r["hour"], r["minute"])
                    for r in self.con.execute(
                        "SELECT name, year, month, day, hour, minute FROM subjects "
                        "WHERE archive_id = ?", (aid,))}
        n = 0
        for r in records:
            if (r.name, r.year, r.month, r.day, r.hour, r.minute) in existing:
                continue
            d = {k: v for k, v in asdict(r).items() if k in FIELDS}
            self.save_subject(Subject(archive_id=aid, tz_name="", **d), commit=False)
            n += 1
        self.con.commit()
        return n
