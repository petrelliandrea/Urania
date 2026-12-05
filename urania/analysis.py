"""Analisi sul tema: stelle fisse, parti arabe, midpoint, distanze, coordinate,
armoniche, lunazioni ed eclissi, effemeridi, bioritmi, ricerche in archivio."""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import swisseph as swe

from .astro import (ASPECT_POINT_KEYS, ASPECTS, ASTEROID_KEYS, EPHE_DIR, Chart, Point,
                    angdiff, black_moon, find_aspects, house_of, norm)
from .predict import BODY_ID, lon_speed, sdiff, year_start

GRID_KEYS = ASPECT_POINT_KEYS[:12] + ASTEROID_KEYS + ASPECT_POINT_KEYS[12:]


def grid_points(chart: Chart) -> list[Point]:
    return [p for k in GRID_KEYS for p in chart.points if p.key == k]


# --- Stelle fisse ----------------------------------------------------------
ALWAYS = {"M44", "M45", "M6", "M7", "M8", "M22", "M31", "NGC869"}   # ammassi classici


@lru_cache(maxsize=1)
def star_catalog() -> list[tuple[str, str, float]]:
    """(nome tradizionale, sigla, magnitudine) dal catalogo di Swiss Ephemeris."""
    out, seen = [], set()
    path = EPHE_DIR / "sefstars.txt"
    if not path.exists():
        return out
    for line in path.read_text(encoding="latin-1").splitlines():
        if not line or line.startswith("#"):
            continue
        f = [x.strip() for x in line.split(",")]
        if len(f) < 14 or not f[0] or f[1] in seen:
            continue
        try:
            mag = float(f[13])
        except ValueError:
            continue
        seen.add(f[1])
        out.append((f[0], f[1], mag))
    return out


@dataclass
class StarHit:
    star: str
    code: str
    mag: float
    lon: float
    lat: float
    point: Point
    orb: float


def fixed_stars(chart: Chart, orb: float = 1.0, max_mag: float = 2.5,
                excluded: frozenset | set = frozenset()) -> list[StarHit]:
    """Stelle congiunte (in longitudine) ai punti del tema entro l'orbita."""
    pts = [p for p in chart.points if p.key in GRID_KEYS]
    hits = []
    for name, code, mag in star_catalog():
        if (mag > max_mag and code not in ALWAYS) or code in excluded:
            continue
        try:
            xx = swe.fixstar2_ut("," + code, chart.jd_ut, swe.FLG_SWIEPH)[0]
        except swe.Error:
            continue
        for p in pts:
            d = angdiff(xx[0], p.lon)
            if d <= orb:
                hits.append(StarHit(name, code, mag, xx[0], xx[1], p, d))
    hits.sort(key=lambda h: (GRID_KEYS.index(h.point.key), h.orb))
    return hits


# --- Parti arabe -----------------------------------------------------------
# nome, primo termine, secondo termine: Parte = ASC + primo - secondo
ARABIC_PARTS = [
    ("Fortuna", "luna", "sole"), ("Spirito", "sole", "luna"),
    ("Amore", "venere", "sole"), ("Matrimonio", "dsc", "venere"),
    ("Passione", "marte", "sole"), ("Commercio", "mercurio", "sole"),
    ("Onore e fama", "giove", "sole"), ("Padre", "sole", "saturno"),
    ("Madre", "luna", "venere"), ("Figli", "giove", "luna"),
    ("Fratelli", "giove", "saturno"), ("Amici", "luna", "mercurio"),
    ("Fede", "mercurio", "luna"), ("Eredità", "luna", "saturno"),
    ("Malattia", "marte", "saturno"), ("Morte", "c8", "luna"),
    ("Viaggi", "c9", "mc"), ("Destino", "saturno", "sole"),
]
PART_LABEL = {"dsc": "Discendente", "c8": "cuspide VIII", "c9": "cuspide IX",
              "mc": "Medio Cielo"}


def _term(chart: Chart, key: str) -> float:
    if key == "dsc":
        return norm(chart.asc + 180)
    if key in ("c8", "c9"):
        return chart.cusps[int(key[1]) - 1]
    return chart.point(key).lon


def arabic_parts(chart: Chart, hidden: set | frozenset = frozenset(),
                 custom: list | tuple = ()) -> list[tuple[str, str, float, int]]:
    """(nome, formula, longitudine, casa). Formule diurne, uguali di giorno e di notte."""
    out = []
    for name, a, b in list(ARABIC_PARTS) + [tuple(c) for c in custom]:
        if name in hidden:
            continue
        lon = norm(chart.asc + _term(chart, a) - _term(chart, b))
        la = PART_LABEL.get(a) or chart.point(a).name
        lb = PART_LABEL.get(b) or chart.point(b).name
        out.append((name, f"ASC + {la} − {lb}", lon, house_of(lon, chart.cusps)))
    return out


# --- Midpoint e distanze ---------------------------------------------------
def near_midpoint(a: float, b: float) -> float:
    return norm(a + ((b - a + 180.0) % 360.0 - 180.0) / 2.0)


def midpoint_trees(chart: Chart, orb: float = 1.0) -> list[tuple[Point, Point, Point, float]]:
    """(punto, A, B, scarto): il punto cade sul midpoint A/B o a 45°, 90°, 135°, 180°
    da esso (aspetti duri, modulo 45° come negli alberi di Ebertin)."""
    pts = grid_points(chart)
    out = []
    for p in pts:
        for i, a in enumerate(pts):
            for b in pts[i + 1:]:
                if p is a or p is b:
                    continue
                d = (p.lon - near_midpoint(a.lon, b.lon)) % 45.0
                d = min(d, 45.0 - d)
                if d <= orb:
                    out.append((p, a, b, d))
    out.sort(key=lambda r: (GRID_KEYS.index(r[0].key), r[3]))
    return out


# --- Coordinate planetarie -------------------------------------------------
def coordinates(chart: Chart) -> list[tuple[Point, float, float, float, float]]:
    """(punto, ascensione retta, declinazione, azimut da nord, altezza)."""
    out = []
    eps = swe.calc_ut(chart.jd_ut, swe.ECL_NUT, 0)[0][0]
    for p in chart.points:
        ra, decl, _ = swe.cotrans((p.lon, p.lat, 1.0), -eps)
        az, alt, _ = swe.azalt(chart.jd_ut, swe.ECL2HOR, (chart.lon, chart.lat, 0.0),
                               0.0, 0.0, (p.lon, p.lat, 1.0))
        out.append((p, norm(ra), decl, norm(az + 180.0), alt))
    return out


# --- Armoniche -------------------------------------------------------------
def harmonic_chart(base: Chart, n: int, orbs: list[float], minor: bool = False) -> Chart:
    """Ogni posizione moltiplicata per n (modulo 360). Non domificato: le case
    sono dodici settori uguali a partire dall'Ascendente di armonica."""
    asc = norm(base.asc * n)
    cusps = [norm(asc + 30.0 * i) for i in range(12)]
    pts = []
    for p in base.points:
        lon = norm(p.lon * n)
        pts.append(Point(p.key, p.name, p.abbr, p.glyph, lon, is_angle=p.is_angle,
                         house=house_of(lon, cusps)))
    chart = Chart(base.jd_ut, base.lat, base.lon, f"Armonica {n}", pts, cusps, asc,
                  norm(base.mc * n))
    chart.aspects = find_aspects(chart, orbs, minor)
    return chart


# --- Lunazioni ed eclissi --------------------------------------------------
PHASES = [(0.0, "Luna Nuova"), (90.0, "Primo Quarto"), (180.0, "Luna Piena"),
          (270.0, "Ultimo Quarto")]


def _elong(jd: float) -> float:
    return norm(lon_speed("luna", jd)[0] - lon_speed("sole", jd)[0])


def _phase_times(target: float, jd0: float, jd1: float) -> list[float]:
    out, t = [], jd0
    f = sdiff(_elong(t), target)
    while t < jd1:
        t2 = min(t + 0.5, jd1)
        f2 = sdiff(_elong(t2), target)
        if f * f2 < 0 and abs(f - f2) < 180:
            a, b, fa = t, t2, f
            for _ in range(40):
                m = (a + b) / 2
                fm = sdiff(_elong(m), target)
                if fa * fm <= 0:
                    b = m
                else:
                    a, fa = m, fm
            out.append((a + b) / 2)
        t, f = t2, f2
    return out


def _eclipses(jd0: float, jd1: float) -> list[tuple[float, str]]:
    out = []
    for finder, kind in ((swe.sol_eclipse_when_glob, "di Sole"), (swe.lun_eclipse_when, "di Luna")):
        t = jd0 - 1
        while True:
            flags, tret = finder(t, swe.FLG_MOSEPH, 0)
            if tret[0] > jd1:
                break
            name = ("totale" if flags & swe.ECL_TOTAL else
                    "anulare-totale" if flags & swe.ECL_ANNULAR_TOTAL else
                    "anulare" if flags & swe.ECL_ANNULAR else
                    "parziale" if flags & swe.ECL_PARTIAL else
                    "di penombra" if flags & swe.ECL_PENUMBRAL else "")
            out.append((tret[0], f"Eclissi {kind} {name}".strip()))
            t = tret[0] + 10
    return out


def lunations(jd0: float, jd1: float, quarters: bool = False) -> list[tuple[float, str, float, str]]:
    """(istante, fase, longitudine della Luna, eclissi)."""
    ecl = _eclipses(jd0, jd1)
    out = []
    for target, name in PHASES:
        if not quarters and target in (90.0, 270.0):
            continue
        for jd in _phase_times(target, jd0, jd1):
            note = next((e[1] for e in ecl if abs(e[0] - jd) < 0.7), "")
            out.append((jd, name, lon_speed("luna", jd)[0], note))
    out.sort()
    return out


def prenatal_new_moon(jd_birth: float) -> float:
    return _phase_times(0.0, jd_birth - 31, jd_birth)[-1]


# --- Effemeridi ------------------------------------------------------------
def ephemeris(key: str, jd0: float, step: float, rows: int = 40
              ) -> list[tuple[float, float, float]]:
    """(istante, longitudine, moto giornaliero)."""
    if key in BODY_ID:
        return [(jd0 + i * step, *lon_speed(key, jd0 + i * step)) for i in range(rows)]
    out = []
    for i in range(rows):
        if key == "lunanera":
            out.append((jd0 + i * step, *black_moon(jd0 + i * step)))
            continue
        xx = swe.calc_ut(jd0 + i * step, swe.TRUE_NODE, swe.FLG_MOSEPH | swe.FLG_SPEED)[0]
        out.append((jd0 + i * step, xx[0], xx[3]))
    return out


# --- Bioritmi --------------------------------------------------------------
CYCLES = [("Fisico", 23), ("Emotivo", 28), ("Intellettuale", 33)]


def biorhythm(days_since_birth: float) -> list[float]:
    return [math.sin(2 * math.pi * days_since_birth / period) for _n, period in CYCLES]


def biorhythm_affinity(days_a: float, days_b: float) -> list[float]:
    """Affinita' di coppia per ciclo, 0-100: 100 = cicli in fase, 0 = in opposizione."""
    out = []
    for _n, period in CYCLES:
        d = abs(days_a - days_b) % period
        out.append(100.0 * abs(1.0 - 2.0 * d / period))
    return out


# --- Ricerche in archivio --------------------------------------------------
def matches(chart: Chart, point_sign: tuple[str, int] | None = None,
            point_house: tuple[str, int] | None = None,
            aspect: tuple[str, str, str] | None = None) -> bool:
    if point_sign and chart.point(point_sign[0]).sign != point_sign[1]:
        return False
    if point_house and chart.point(point_house[0]).house != point_house[1]:
        return False
    if aspect:
        a, key, b = aspect
        if not any(x.key == key and {x.p1.key, x.p2.key} == {a, b} for x in chart.aspects):
            return False
    return True
