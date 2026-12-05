"""Lettura degli archivi dati di Explorer (file .ST1 / .ST2 / .ST3).

Formato ricavato dall'analisi dei file (record a lunghezza fissa con stringhe
in stile Pascal: 1 byte di lunghezza + caratteri):

  .ST1  record di 44 byte : flag(1) + nome(38) + numero record(5 cifre)
  .ST2  record di 385 byte: dati di nascita e posizioni precalcolate
  .ST3  record di 284 byte: 4 righe di annotazioni (stringhe di 70 caratteri)

Il record 0 di ogni file e' un'intestazione.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path



def _decode(raw: bytes) -> str:
    """I testi inseriti da Windows sono cp1252; quelli ereditati dalle vecchie
    versioni DOS sono cp850 e contengono byte non validi in cp1252."""
    # in cp850 le lettere accentate stanno tra 0x80 e 0x9F, zona che in cp1252
    # contiene solo simboli tipografici improbabili in questi archivi
    if any(0x80 <= b <= 0x9F for b in raw):
        return raw.decode("cp850", "replace")
    return raw.decode("cp1252", "replace")

ST1_LEN, ST2_LEN, ST3_LEN = 44, 385, 284

# offset e lunghezza massima dei campi stringa nel record .ST2
F_DATETIME = (0, 20)
F_PLACE = (21, 39)
F_CALENDAR = (61, 2)
F_COUNTRY = (64, 20)
F_PLANETS = (85, 72)
F_HOUSES = (158, 60)
F_CLASSIF = (344, 20)
F_ACTIVITY = (365, 13)

SIGN_LETTERS = "ATGNLVBSRCQP"  # Ariete ... Pesci
PLANET_LETTERS = {
    "e": "sole", "l": "luna", "m": "mercurio", "v": "venere", "a": "marte",
    "g": "giove", "s": "saturno", "u": "urano", "n": "nettuno", "p": "plutone",
    "d": "nodo",
}


@dataclass
class ExplorerRecord:
    name: str
    year: int
    month: int
    day: int
    hour: int
    minute: int
    utc_offset: float          # ore a EST di Greenwich (Italia inverno = +1)
    lat: float                 # gradi, nord positivo
    lon: float                 # gradi, est positivo
    place: str
    country: str
    calendar: str              # "GR" gregoriano, "GI" giuliano
    activity: str = ""
    classification: str = ""
    notes: str = ""
    stored_positions: dict = field(default_factory=dict)   # nome -> longitudine
    stored_cusps: dict = field(default_factory=dict)       # casa -> longitudine


def _pstr(buf: bytes, off: int, maxlen: int) -> str:
    n = min(buf[off], maxlen)
    return _decode(buf[off + 1: off + 1 + n]).replace("\x00", "").strip()


_COORD = re.compile(r"^(\d{2})([NS])(\d{2})-(\d{3})([EW])(\d{2})(.*)$", re.S)
_DT = re.compile(r"^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})\s*([+-]?\d+(?:[.,]\d+)?)?")


def parse_coords(text: str):
    """'45N04-007E40TORINO' -> (45.0667, 7.6667, 'TORINO')."""
    m = _COORD.match(text)
    if not m:
        return None
    lat = int(m[1]) + int(m[3]) / 60
    lon = int(m[4]) + int(m[6]) / 60
    if m[2] == "S":
        lat = -lat
    if m[5] == "W":
        lon = -lon
    place = re.sub(r"\*([A-Z]{2})\*", r"(\1)", m[7])
    return lat, lon, re.sub(r"\s+", " ", place).strip()


def _parse_planets(s: str) -> dict:
    out = {}
    for m in re.finditer(r"([a-z])([A-Z])(\d{2})(\d{2})", s):
        name = PLANET_LETTERS.get(m[1])
        sign = SIGN_LETTERS.find(m[2])
        if name and sign >= 0:
            # m[3] = gradi interi nel segno (troncati); m[4] non e' usato qui
            out[name] = sign * 30 + int(m[3])
    return out


def _parse_houses(s: str) -> dict:
    out = {}
    for m in re.finditer(r"(\d{2})([A-Z])(\d{2})", s):
        sign = SIGN_LETTERS.find(m[2])
        if sign >= 0 and 1 <= int(m[1]) <= 12:
            out[int(m[1])] = sign * 30 + int(m[3])
    return out


def archive_names(folder: str | Path) -> list[str]:
    """Nomi degli archivi presenti nella cartella (con tutte e tre le sezioni)."""
    folder = Path(folder)
    found = {}
    for p in folder.iterdir():
        if p.suffix.lower() in (".st1", ".st2", ".st3"):
            found.setdefault(p.stem.upper(), set()).add(p.suffix.lower())
    return sorted(n for n, exts in found.items() if {".st1", ".st2"} <= exts)


def _find(folder: Path, stem: str, ext: str) -> Path | None:
    for p in folder.iterdir():
        if p.stem.upper() == stem.upper() and p.suffix.lower() == ext:
            return p
    return None


def read_archive(folder: str | Path, name: str) -> tuple[list[ExplorerRecord], list[str]]:
    """Legge un archivio. Ritorna (record, avvisi)."""
    folder = Path(folder)
    st1 = _find(folder, name, ".st1").read_bytes()
    st2 = _find(folder, name, ".st2").read_bytes()
    p3 = _find(folder, name, ".st3")
    st3 = p3.read_bytes() if p3 else b""

    records, warnings = [], []
    # se la sezione .ST3 e' molto piu' corta della .ST2 non appartiene a questo
    # archivio (succede con BANK): in quel caso le annotazioni vengono ignorate
    n2, n3 = len(st2) // ST2_LEN, len(st3) // ST3_LEN
    notes_ok = n3 >= n2 - 1 or n2 <= 2
    if st3 and not notes_ok and any(st3):
        warnings.append("annotazioni (.ST3) non allineate all'archivio: ignorate")
    for i in range(1, len(st1) // ST1_LEN):
        idx = st1[i * ST1_LEN:(i + 1) * ST1_LEN]
        flag = idx[:1]
        subj = _decode(idx[1:39]).replace("\x00", "").strip()
        num = idx[39:44].decode("ascii", "replace")
        if flag != b"+" or not subj or not num.isdigit():
            continue
        n = int(num)
        rec = st2[n * ST2_LEN:(n + 1) * ST2_LEN]
        if n == 0 or len(rec) < ST2_LEN:
            warnings.append(f"{subj}: record dati mancante")
            continue
        dt = _DT.match(_pstr(rec, *F_DATETIME))
        coords = parse_coords(_pstr(rec, *F_PLACE))
        if not dt or not coords:
            warnings.append(f"{subj}: data o coordinate non leggibili")
            continue
        corr = float((dt[6] or "0").replace(",", "."))
        notes = ""
        if notes_ok and len(st3) >= (n + 1) * ST3_LEN:
            blk = st3[n * ST3_LEN:(n + 1) * ST3_LEN]
            lines = [_pstr(blk, k * 71, 70) for k in range(4)]
            notes = "\n".join(l for l in lines if l)
        records.append(ExplorerRecord(
            name=subj,
            year=int(dt[1]), month=int(dt[2]), day=int(dt[3]),
            hour=int(dt[4]), minute=int(dt[5]),
            utc_offset=-corr,   # Explorer salva la correzione da SOMMARE all'ora locale
            lat=coords[0], lon=coords[1], place=coords[2],
            country=_pstr(rec, *F_COUNTRY),
            calendar=_pstr(rec, *F_CALENDAR) or "GR",
            activity=_pstr(rec, *F_ACTIVITY).strip("* "),
            classification=_pstr(rec, *F_CLASSIF),
            notes=notes,
            stored_positions=_parse_planets(_pstr(rec, *F_PLANETS)),
            stored_cusps=_parse_houses(_pstr(rec, *F_HOUSES)),
        ))
    return records, warnings
