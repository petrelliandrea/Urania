"""Costruisce l'archivio localita' (urania/data/geo.db) dai dati di GeoNames.

Uso:
    python tools/build_geo.py <cartella sorgenti> <geo.db di destinazione>

La cartella sorgenti deve contenere, scaricati da
https://download.geonames.org/export/dump/ :
    cities500.zip            localita' del mondo con piu' di 500 abitanti
    IT.zip                   tutte le localita' italiane (comuni e frazioni)
    alt/IT.zip               alternatenames/IT.zip, per i nomi in italiano
    countryInfo.txt          elenco degli stati

Dati GeoNames, licenza Creative Commons Attribution 4.0.
"""
from __future__ import annotations

import io
import re
import sqlite3
import sys
import unicodedata
import zipfile
from pathlib import Path

PAESI = {
    "AD": "Andorra", "AE": "Emirati Arabi Uniti", "AF": "Afghanistan", "AL": "Albania",
    "AM": "Armenia", "AO": "Angola", "AR": "Argentina", "AT": "Austria", "AU": "Australia",
    "AZ": "Azerbaigian", "BA": "Bosnia ed Erzegovina", "BD": "Bangladesh", "BE": "Belgio",
    "BG": "Bulgaria", "BO": "Bolivia", "BR": "Brasile", "BY": "Bielorussia", "CA": "Canada",
    "CD": "Congo (Rep. Dem.)", "CH": "Svizzera", "CI": "Costa d'Avorio", "CL": "Cile",
    "CM": "Camerun", "CN": "Cina", "CO": "Colombia", "CR": "Costa Rica", "CU": "Cuba",
    "CY": "Cipro", "CZ": "Repubblica Ceca", "DE": "Germania", "DK": "Danimarca",
    "DO": "Repubblica Dominicana", "DZ": "Algeria", "EC": "Ecuador", "EE": "Estonia",
    "EG": "Egitto", "ER": "Eritrea", "ES": "Spagna", "ET": "Etiopia", "FI": "Finlandia",
    "FR": "Francia", "GB": "Regno Unito", "GE": "Georgia", "GH": "Ghana", "GR": "Grecia",
    "GT": "Guatemala", "HK": "Hong Kong", "HN": "Honduras", "HR": "Croazia", "HT": "Haiti",
    "HU": "Ungheria", "ID": "Indonesia", "IE": "Irlanda", "IL": "Israele", "IN": "India",
    "IQ": "Iraq", "IR": "Iran", "IS": "Islanda", "IT": "Italia", "JM": "Giamaica",
    "JO": "Giordania", "JP": "Giappone", "KE": "Kenya", "KH": "Cambogia",
    "KP": "Corea del Nord", "KR": "Corea del Sud", "KW": "Kuwait", "KZ": "Kazakistan",
    "LB": "Libano", "LI": "Liechtenstein", "LK": "Sri Lanka", "LT": "Lituania",
    "LU": "Lussemburgo", "LV": "Lettonia", "LY": "Libia", "MA": "Marocco", "MC": "Monaco",
    "MD": "Moldavia", "ME": "Montenegro", "MG": "Madagascar", "MK": "Macedonia del Nord",
    "MM": "Myanmar", "MN": "Mongolia", "MT": "Malta", "MX": "Messico", "MY": "Malaysia",
    "MZ": "Mozambico", "NG": "Nigeria", "NI": "Nicaragua", "NL": "Paesi Bassi",
    "NO": "Norvegia", "NP": "Nepal", "NZ": "Nuova Zelanda", "PA": "Panama", "PE": "Perù",
    "PH": "Filippine", "PK": "Pakistan", "PL": "Polonia", "PR": "Porto Rico",
    "PS": "Palestina", "PT": "Portogallo", "PY": "Paraguay", "QA": "Qatar", "RO": "Romania",
    "RS": "Serbia", "RU": "Russia", "SA": "Arabia Saudita", "SD": "Sudan", "SE": "Svezia",
    "SG": "Singapore", "SI": "Slovenia", "SK": "Slovacchia", "SM": "San Marino",
    "SN": "Senegal", "SO": "Somalia", "SV": "El Salvador", "SY": "Siria", "TH": "Thailandia",
    "TN": "Tunisia", "TR": "Turchia", "TW": "Taiwan", "TZ": "Tanzania", "UA": "Ucraina",
    "UG": "Uganda", "US": "Stati Uniti", "UY": "Uruguay", "UZ": "Uzbekistan",
    "VA": "Città del Vaticano", "VE": "Venezuela", "VN": "Vietnam", "XK": "Kosovo",
    "YE": "Yemen", "ZA": "Sudafrica", "ZM": "Zambia", "ZW": "Zimbabwe",
}

SKIP_CODES = {"PPLX", "PPLH", "PPLQ", "PPLW", "PPLCH"}


def fold(text: str) -> str:
    """Forma di ricerca: maiuscole senza accenti ne' punteggiatura."""
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c)).upper()
    return re.sub(r"[^A-Z0-9]+", " ", t).strip()


def rows(zip_path: Path, member: str):
    with zipfile.ZipFile(zip_path) as z, z.open(member) as f:
        for line in io.TextIOWrapper(f, encoding="utf-8"):
            yield line.rstrip("\n").split("\t")


def main(src: Path, dest: Path) -> None:
    paesi = dict(PAESI)
    for line in (src / "countryInfo.txt").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            c = line.split("\t")
            paesi.setdefault(c[0], c[4])

    # nomi italiani delle localita' italiane
    it_pref, it_names = {}, {}
    for c in rows(src / "alt" / "IT.zip", "IT.txt"):
        if len(c) < 8 or c[2] != "it" or c[6] == "1" or c[7] == "1":
            continue
        gid = int(c[1])
        it_names.setdefault(gid, []).append(c[3])
        if c[4] == "1":
            it_pref.setdefault(gid, c[3])

    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    con = sqlite3.connect(dest)
    con.executescript("""
        CREATE TABLE places (id INTEGER PRIMARY KEY, name TEXT, admin TEXT, cc TEXT,
            country TEXT, lat REAL, lon REAL, tz TEXT, pop INTEGER);
        CREATE TABLE alt (s TEXT, id INTEGER, main INTEGER, PRIMARY KEY (s, id)) WITHOUT ROWID;
    """)
    seen: set[int] = set()
    n_alt = 0

    def add(c: list[str], italy: bool) -> None:
        nonlocal n_alt
        gid = int(c[0])
        if gid in seen or c[6] != "P" or c[7] in SKIP_CODES or not c[17]:
            return
        seen.add(gid)
        cc, pop = c[8], int(c[14] or 0)
        name, keys, extra = c[1], {fold(c[1]), fold(c[2])}, set()
        if italy:
            names = it_names.get(gid, [])
            if gid in it_pref:
                name = it_pref[gid]
            elif names and c[1] not in names:
                name = names[0]
            keys |= {fold(n) for n in names} | {fold(name)}
            admin = c[11] if re.fullmatch(r"[A-Z]{2}", c[11]) else ""
        else:
            admin = c[10] if cc in ("US", "CA") and re.fullmatch(r"[A-Z]{2}", c[10]) else ""
            if pop >= 15000:  # nomi alternativi (es. Parigi, Londra) solo per le citta'
                extra = {fold(a) for a in c[3].split(",")}
        con.execute("INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?)",
                    (gid, name, admin, cc, paesi.get(cc, cc), float(c[4]), float(c[5]),
                     c[17], pop))
        # main = 1: nome principale o italiano; 0: nome alternativo in altre lingue
        keys = {k for k in keys if len(k) >= 2}
        extra = {k for k in extra if len(k) >= 2} - keys
        con.executemany("INSERT OR IGNORE INTO alt VALUES (?,?,?)",
                        [(k, gid, 1) for k in keys] + [(k, gid, 0) for k in extra])
        n_alt += len(keys) + len(extra)

    for c in rows(src / "IT.zip", "IT.txt"):
        add(c, True)
    n_it = len(seen)
    for c in rows(src / "cities500.zip", "cities500.txt"):
        if c[8] != "IT":
            add(c, False)
    con.commit()
    con.execute("VACUUM")
    con.close()
    print(f"{len(seen)} localita' ({n_it} italiane), {n_alt} chiavi di ricerca, "
          f"{dest.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
