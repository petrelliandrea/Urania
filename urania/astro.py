"""Motore di calcolo astrologico basato su Swiss Ephemeris.

Usa le effemeridi analitiche di Moshier incluse nella libreria (nessun file
dati esterno): precisione dell'ordine del secondo d'arco per i pianeti.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import swisseph as swe

from . import morpurgo

EPHE_DIR = Path(__file__).parent / "data" / "ephe"
swe.set_ephe_path(str(EPHE_DIR))

SIGNS = ["Ariete", "Toro", "Gemelli", "Cancro", "Leone", "Vergine",
         "Bilancia", "Scorpione", "Sagittario", "Capricorno", "Acquario", "Pesci"]
SIGN_GLYPHS = [chr(0x2648 + i) + "︎" for i in range(12)]
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]

# chiave, nome, sigla, glifo, corpo Swiss Ephemeris
BODIES = [
    ("sole", "Sole", "SOLE", "☉", swe.SUN),
    ("luna", "Luna", "LUNA", "☽", swe.MOON),
    ("mercurio", "Mercurio", "MERC", "☿", swe.MERCURY),
    ("venere", "Venere", "VENE", "♀︎", swe.VENUS),
    ("marte", "Marte", "MART", "♂︎", swe.MARS),
    ("giove", "Giove", "GIOV", "♃", swe.JUPITER),
    ("saturno", "Saturno", "SATU", "♄", swe.SATURN),
    ("urano", "Urano", "URAN", "♅", swe.URANUS),
    ("nettuno", "Nettuno", "NETT", "♆", swe.NEPTUNE),
    ("plutone", "Plutone", "PLUT", "♇", swe.PLUTO),
]

# Asteroidi e Chirone: richiedono i file seas_*.se1 in urania/data/ephe
ASTEROIDS = [
    ("cerere", "Cerere", "CERE", "⚳", swe.CERES),
    ("pallade", "Pallade", "PALL", "⚴", swe.PALLAS),
    ("giunone", "Giunone", "GIUN", "⚵", swe.JUNO),
    ("vesta", "Vesta", "VEST", "⚶", swe.VESTA),
    ("chirone", "Chirone", "CHIR", "⚷", swe.CHIRON),
]
# ... e con loro X e Y di Lisa Morpurgo (vedi morpurgo.py), che non hanno bisogno di file
ASTEROID_KEYS = [a[0] for a in ASTEROIDS] + morpurgo.KEYS

# sistemi di domificazione: nome -> codice Swiss Ephemeris
HOUSE_SYSTEMS = {
    "Placido": b"P",
    "Koch": b"K",
    "Regiomontano": b"R",
    "Campano": b"C",
    "Case uguali (da ASC)": b"A",
    "Segni interi": b"W",
    "Porfirio": b"O",
    "Topocentrico": b"T",
}

# chiave, nome, sigla, angolo, maggiore?
ASPECTS = [
    ("cong", "Congiunzione", "CONG", 0.0, True),
    ("ssest", "Semisestile", "SSES", 30.0, False),
    ("dec", "Decile", "DECI", 36.0, False),
    ("nov", "Novile", "NOVI", 40.0, False),
    ("squad", "Semiquadrato", "SQUA", 45.0, False),
    ("sett", "Settile", "SETT", 360.0 / 7, False),
    ("sest", "Sestile", "SEST", 60.0, True),
    ("quint", "Quintile", "QUIN", 72.0, False),
    ("quad", "Quadrato", "QUAD", 90.0, True),
    ("trig", "Trigono", "TRIG", 120.0, True),
    ("sesq", "Sesquiquadrato", "SESQ", 135.0, False),
    ("biq", "Biquintile", "BIQU", 144.0, False),
    ("quinc", "Quinconce", "QCON", 150.0, False),
    ("opp", "Opposizione", "OPPO", 180.0, True),
]

ASPECT_GLYPHS = {
    "cong": "☌", "ssest": "⚺", "dec": "D", "nov": "N", "squad": "∠", "sett": "S",
    "sest": "⚹", "quint": "󰩐", "quad": "□", "trig": "△", "sesq": "⚼",
    "biq": "󰩑", "quinc": "⚻", "opp": "☍",
}
# Quintile e biquintile non esistono nei caratteri di sistema: sono la stella a cinque
# punte (con un piccolo 2 per il biquintile) della stampa originale, ridisegnata in
# data/UraniaSimboli.ttf (tools/make_symbol_font.py) e caricata da chart_widget.

# Nei temi l'originale riporta, oltre ai maggiori, solo i minori "piu' importanti":
# decile, novile e settile hanno un'orbita nei set ma non compaiono in griglia.
CHART_MINORS = {"ssest", "squad", "quint", "sesq", "biq", "quinc"}

# Orbite "set A" dell'originale (14 valori, nell'ordine degli aspetti sopra)
ORBS_A = [10, 1, 1, 1, 1, 1, 4, 1, 6, 8, 1, 1, 1, 9]
ORBS_STRETTE = [6, 1, 1, 1, 1, 1, 3, 1, 5, 5, 1, 1, 1, 6]
ORB_SETS = {"A (normali)": ORBS_A, "B (strette)": ORBS_STRETTE}


@dataclass
class Point:
    key: str
    name: str
    abbr: str
    glyph: str
    lon: float
    lat: float = 0.0
    speed: float = 0.0
    house: int = 0
    is_angle: bool = False

    @property
    def retrograde(self) -> bool:
        # come nell'originale: R anche sul Nodo lunare (quello medio lo e' sempre),
        # mai sulla Luna Nera
        return self.speed < 0 and self.key != "lunanera"

    @property
    def sign(self) -> int:
        return int(self.lon // 30) % 12


@dataclass
class Aspect:
    p1: Point
    p2: Point
    key: str
    name: str
    abbr: str
    angle: float
    exact: float       # distanza angolare effettiva
    orb: float         # scarto dall'aspetto esatto
    major: bool
    applying: bool
    max_orb: float = 0.0   # orbita ammessa dal set in uso


@dataclass
class Chart:
    jd_ut: float
    lat: float
    lon: float
    house_system: str
    points: list[Point]
    cusps: list[float]          # 12 cuspidi, indice 0 = casa I
    asc: float
    mc: float
    aspects: list[Aspect] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)   # corpi non calcolabili

    def point(self, key: str) -> Point:
        return next(p for p in self.points if p.key == key)


def norm(x: float) -> float:
    return x % 360.0


def angdiff(a: float, b: float) -> float:
    """Distanza angolare minima 0..180."""
    d = abs(a - b) % 360.0
    return 360.0 - d if d > 180 else d


def julian_day(year, month, day, hour, minute, utc_offset=0.0, calendar="GR") -> float:
    """Giorno giuliano (UT). utc_offset = ore a est di Greenwich."""
    flag = swe.GREG_CAL if calendar.upper().startswith("GR") else swe.JUL_CAL
    ut = hour + minute / 60.0 - utc_offset
    return swe.julday(year, month, day, ut, flag)


def default_calendar(year, month, day) -> str:
    return "GR" if (year, month, day) >= (1582, 10, 15) else "GI"


def split_lon(lon: float) -> tuple[int, int, int]:
    """(segno, gradi, primi) con i primi arrotondati; un punto a 29°59'40"
    resta a 29°59' del suo segno invece di passare a 0° del successivo."""
    lon = norm(lon)
    sign = int(lon // 30) % 12
    total = min(int(round((lon - 30 * sign) * 60)), 30 * 60 - 1)
    return sign, total // 60, total % 60


def format_lon(lon: float, glyph=False) -> str:
    """274.56 -> '04°33' Capricorno'."""
    sign, deg, mins = split_lon(lon)
    s = SIGN_GLYPHS[sign] if glyph else SIGNS[sign]
    return f"{deg:02d}°{mins:02d}' {s}"


MOON_INCLINATION = 5.1453964     # inclinazione media dell'orbita lunare


def mean_node(jd_ut: float) -> tuple[float, float]:
    """Nodo lunare "medio" come lo calcola l'originale: longitudine e moto.

    Explorer aggiunge al nodo medio delle effemeridi l'equazione annua
    (-0,15° sen M, con M anomalia media del Sole): fino a 9 primi di differenza.
    Verificato su 15 temi salvati dall'originale, scarto entro mezzo primo."""
    xx = swe.calc_ut(jd_ut, swe.MEAN_NODE, swe.FLG_MOSEPH | swe.FLG_SPEED)[0]
    t = (jd_ut - 2451545.0) / 36525.0
    m = math.radians(357.5291092 + 35999.0502909 * t - 0.0001536 * t * t)
    dm = math.radians(35999.0502909 / 36525.0)          # moto di M in radianti al giorno
    return norm(xx[0] - 0.15 * math.sin(m)), xx[3] - 0.15 * math.cos(m) * dm


def black_moon(jd_ut: float) -> tuple[float, float]:
    """Luna Nera (apogeo lunare medio): longitudine e moto giornaliero.

    Come nell'originale e nelle effemeridi tradizionali la longitudine e'
    quella contata lungo l'orbita della Luna a partire dal nodo, non la sua
    proiezione sull'eclittica (che ne differisce fino a 7 primi)."""
    def at(jd: float) -> float:
        f = swe.FLG_MOSEPH
        apo = swe.calc_ut(jd, swe.MEAN_APOG, f)[0][0]
        node = swe.calc_ut(jd, swe.MEAN_NODE, f)[0][0]
        d = math.radians(apo - node)
        u = math.atan2(math.sin(d), math.cos(d) * math.cos(math.radians(MOON_INCLINATION)))
        return norm(node + math.degrees(u))
    lon = at(jd_ut)
    return lon, (at(jd_ut + 0.5) - at(jd_ut - 0.5) + 180.0) % 360.0 - 180.0


def house_of(lon: float, cusps: list[float]) -> int:
    for i in range(12):
        a, b = cusps[i], cusps[(i + 1) % 12]
        if norm(lon - a) < norm(b - a):
            return i + 1
    return 1


def compute_chart(jd_ut: float, lat: float, lon: float,
                  house_system: str = "Placido", true_node: bool = False,
                  orbs: list[float] | None = None,
                  minor_aspects: bool = False, asteroids: bool = False,
                  chiron_xy: bool | None = None) -> Chart:
    """`asteroids`: Cerere, Pallade, Giunone, Vesta. `chiron_xy`: Chirone e gli X e Y
    di Morpurgo; se non indicato segue `asteroids` (tutti insieme, come una volta)."""
    if chiron_xy is None:
        chiron_xy = asteroids
    flags = swe.FLG_MOSEPH | swe.FLG_SPEED
    pts: list[Point] = []
    for key, name, abbr, glyph, body in BODIES:
        xx = swe.calc_ut(jd_ut, body, flags)[0]
        pts.append(Point(key, name, abbr, glyph, xx[0], xx[1], xx[3]))
    if true_node:
        xx = swe.calc_ut(jd_ut, swe.TRUE_NODE, flags)[0]
        pts.append(Point("nodo", "Nodo Lunare", "NODO", "☊", xx[0], xx[1], xx[3]))
    else:
        lon_n, speed_n = mean_node(jd_ut)
        pts.append(Point("nodo", "Nodo Lunare", "NODO", "☊", lon_n, 0.0, speed_n))
    # Luna Nera = apogeo lunare medio, come nell'originale
    lon_bm, speed_bm = black_moon(jd_ut)
    pts.append(Point("lunanera", "Luna Nera", "L.NE", "⚸", lon_bm, 0.0, speed_bm))

    missing = []
    for key, name, abbr, glyph, body in ASTEROIDS:
        if not (chiron_xy if key == "chirone" else asteroids):
            continue
        try:
            xx = swe.calc_ut(jd_ut, body, swe.FLG_SWIEPH | swe.FLG_SPEED)[0]
            pts.append(Point(key, name, abbr, glyph, xx[0], xx[1], xx[3]))
        except swe.Error:
            missing.append(name)   # data fuori dall'intervallo dei file
    if chiron_xy:
        for key, name, abbr, glyph, _table in morpurgo.BODIES:
            try:
                pts.append(Point(key, name, abbr, glyph, *morpurgo.position(key, jd_ut)))
            except ValueError:
                missing.append(name)   # prima del 1600 o dopo il 2400

    hsys = HOUSE_SYSTEMS.get(house_system, b"P")
    cusps, ascmc = swe.houses(jd_ut, lat, lon, hsys)
    # alcune versioni della libreria restituiscono 13 valori (indice 0 inutilizzato)
    cusps = list(cusps)[-12:]
    asc, mc, vertex = ascmc[0], ascmc[1], ascmc[3]

    pts.append(Point("asc", "Ascendente", "ASND", "AS", asc, is_angle=True))
    pts.append(Point("mc", "Medio Cielo", "M.CI", "MC", mc, is_angle=True))
    pts.append(Point("vertex", "Vertex", "VERT", "Vx", vertex, is_angle=True))
    sun, moon = pts[0].lon, pts[1].lon
    pts.append(Point("fortuna", "Parte di Fortuna", "FORT", "⊗",
                     norm(asc + moon - sun), is_angle=True))
    for p in pts:
        p.house = house_of(p.lon, cusps)

    chart = Chart(jd_ut, lat, lon, house_system, pts, cusps, asc, mc, missing=missing)
    chart.aspects = find_aspects(chart, orbs or ORBS_A, minor_aspects)
    return chart


ASPECT_POINT_KEYS = ["sole", "luna", "mercurio", "venere", "marte", "giove", "saturno",
                     "urano", "nettuno", "plutone", "nodo", "lunanera", "asc", "mc"]


def find_aspects(chart: Chart, orbs: list[float], minor: bool = False) -> list[Aspect]:
    pts = [chart.point(k) for k in ASPECT_POINT_KEYS]
    pts[12:12] = [p for p in chart.points if p.key in ASTEROID_KEYS]
    out = []
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            if a.is_angle and b.is_angle:
                continue
            d = angdiff(a.lon, b.lon)
            best = None
            for (key, name, abbr, ang, major), orb in zip(ASPECTS, orbs):
                if not major and not (minor and key in CHART_MINORS):
                    continue
                dev = abs(d - ang)
                if dev <= orb and (best is None or dev < best[1]):
                    best = ((key, name, abbr, ang, major), dev, orb)
            if best:
                (key, name, abbr, ang, major), dev, max_orb = best
                # in avvicinamento se, un istante dopo, lo scarto diminuisce
                dt = 0.01
                d2 = angdiff(a.lon + a.speed * dt, b.lon + b.speed * dt)
                out.append(Aspect(a, b, key, name, abbr, ang, d, dev, major,
                                  abs(d2 - ang) < dev, max_orb))
    return out


def text_report(title: str, subtitle: str, chart: Chart) -> str:
    """Tabulato testuale nello stile dell'originale."""
    L = []
    w = 78
    for line in (title, subtitle):
        L.append(line.center(w).rstrip())
    L += ["", "LONGITUDINE DEI PIANETI".center(w).rstrip()]
    for p in chart.points:
        r = " R" if p.retrograde else "  "
        L.append(f"      {p.name.upper():<17}{format_lon(p.lon).upper():<22}"
                 f"{ROMAN[p.house - 1]:<5}{r}")
    L += ["", f"CUSPIDI DELLE CASE ({chart.house_system.upper()})".center(w).rstrip()]
    for i in range(6):
        L.append(f"          {ROMAN[i]:<5}{format_lon(chart.cusps[i]).upper():<24}"
                 f"{ROMAN[i + 6]:<5}{format_lon(chart.cusps[i + 6]).upper()}")
    L += ["", "ASPETTI PLANETARI (TRA PARENTESI IL VALORE ESATTO)".center(w).rstrip()]
    cells = [f"{a.p1.abbr:<4} {a.abbr} {a.p2.abbr:<4} ({a.exact:6.2f})" for a in chart.aspects]
    for i in range(0, len(cells), 3):
        L.append("  " + "   ".join(cells[i:i + 3]))
    return "\n".join(L) + "\n"
