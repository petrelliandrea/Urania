"""Secondo blocco di analisi: modelli planetari, forza dei pianeti, ayanamsa,
arco Sole-Luna, tema di gruppo, effemeridi grafiche, calendario dei transiti,
astrocartografia."""
from __future__ import annotations

import math

import swisseph as swe

from .analysis import _phase_times
from .astro import (ASPECT_POINT_KEYS, BODIES, HOUSE_SYSTEMS, SIGNS, Chart, Point, angdiff,
                    find_aspects, house_of, norm)
from .predict import BODY_ID, MAJOR, lon_speed

PLANETS = [b[0] for b in BODIES]


# --- Modelli planetari (M. E. Jones) ---------------------------------------
def planetary_pattern(chart: Chart) -> tuple[str, str]:
    """(modello, spiegazione). Criteri approssimati, applicati per esclusione
    ai dieci pianeti (senza ASC, MC, Nodo, Luna Nera)."""
    lons = sorted(chart.point(k).lon for k in PLANETS)
    n = len(lons)
    gaps = [(lons[(i + 1) % n] - lons[i]) % 360.0 for i in range(n)]
    biggest = max(gaps)
    span = 360.0 - biggest
    if span <= 120:
        return "Cuneo", f"tutti i pianeti entro {span:.0f}°"
    if span <= 180:
        return "Tazza", f"tutti i pianeti entro {span:.0f}°"
    # un pianeta isolato (manico) e gli altri nove raggruppati
    best = None
    for i in range(n):
        rest = lons[:i] + lons[i + 1:]
        g = [(rest[(j + 1) % 9] - rest[j]) % 360.0 for j in range(9)]
        arc = 360.0 - max(g)
        alone = min(gaps[i], gaps[i - 1])
        if alone >= 30 and (best is None or arc < best[0]):
            best = (arc, i)
    if best and best[0] <= 120:
        return "Ventaglio", f"nove pianeti entro {best[0]:.0f}° e uno isolato"
    if best and best[0] <= 180:
        return "Secchio", f"nove pianeti entro {best[0]:.0f}° e uno isolato a fare da manico"
    wide = sorted((g for g in gaps if g >= 50), reverse=True)
    if len(wide) == 2:
        return "Clessidra", f"due gruppi separati da vuoti di {wide[0]:.0f}° e {wide[1]:.0f}°"
    if biggest >= 110 and len(wide) == 1:
        return "Locomotiva", f"un arco vuoto di {biggest:.0f}°"
    if len(wide) == 3:
        return "Treppiede", "tre gruppi separati da vuoti di " + ", ".join(f"{g:.0f}°" for g in wide)
    return "Spruzzato", f"pianeti distribuiti su tutto lo zodiaco (vuoto maggiore {biggest:.0f}°)"


# --- Forza dei pianeti -----------------------------------------------------
RULERS = [["marte"], ["venere"], ["mercurio"], ["luna"], ["sole"], ["mercurio"], ["venere"],
          ["marte", "plutone"], ["giove"], ["saturno"], ["saturno", "urano"],
          ["giove", "nettuno"]]
EXALT = {"sole": 0, "luna": 1, "mercurio": 5, "venere": 11, "marte": 9, "giove": 3,
         "saturno": 6}
ELEMENTS = ["Fuoco", "Terra", "Aria", "Acqua"]


def planet_strength(chart: Chart) -> list[tuple[Point, int, list[str]]]:
    """Graduatoria dei pianeti con punteggio trasparente (NON e' il metodo
    Viterbi ne' quello di Volguine): dignita', angolarita', governo, aspetti."""
    asc_sign = int(chart.asc // 30) % 12
    sun_sign = chart.point("sole").sign
    out = []
    for key in PLANETS:
        p = chart.point(key)
        score, why = 0, []

        def add(v: int, text: str) -> None:
            nonlocal score
            score += v
            why.append(f"{text} {v:+d}")
        if key in ("sole", "luna"):
            add(2, "luminare")
        if key in RULERS[p.sign]:
            add(5, "domicilio")
        if key in RULERS[(p.sign + 6) % 12]:
            add(-4, "esilio")
        if EXALT.get(key) == p.sign:
            add(4, "esaltazione")
        if key in EXALT and (EXALT[key] + 6) % 12 == p.sign:
            add(-3, "caduta")
        if p.house in (1, 4, 7, 10):
            add(4, "casa angolare")
        elif p.house in (2, 5, 8, 11):
            add(2, "casa succedente")
        for ang, name in ((chart.asc, "Ascendente"), (chart.mc, "Medio Cielo")):
            if angdiff(p.lon, ang) <= 8:
                add(4, f"congiunto {name}")
        if key in RULERS[asc_sign]:
            add(3, "governa l'Ascendente")
        if key in RULERS[sun_sign] and key != "sole":
            add(2, "governa il segno solare")
        n = sum(1 for a in chart.aspects if a.major and key in (a.p1.key, a.p2.key))
        if n:
            add(n, f"{n} aspetti maggiori")
        out.append((p, score, why))
    out.sort(key=lambda r: -r[1])
    return out


def strength_by_sign(rows) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    signs, elems = [0] * 12, [0] * 4
    for p, score, _why in rows:
        signs[p.sign] += score
        elems[p.sign % 4] += score
    return ([(SIGNS[i], v) for i, v in enumerate(signs) if v],
            list(zip(ELEMENTS, elems)))


# --- Ayanamsa --------------------------------------------------------------
AYANAMSAS = {"Lahiri": swe.SIDM_LAHIRI, "Fagan-Bradley": swe.SIDM_FAGAN_BRADLEY,
             "Raman": swe.SIDM_RAMAN, "Krishnamurti": swe.SIDM_KRISHNAMURTI}


def ayanamsa(jd: float, name: str) -> float:
    swe.set_sid_mode(AYANAMSAS[name])
    value = swe.get_ayanamsa_ut(jd)
    swe.set_sid_mode(swe.SIDM_FAGAN_BRADLEY)
    return value


# --- Arco di fase Sole-Luna (metodo Jonas) ---------------------------------
def phase_arc(chart: Chart) -> float:
    return norm(chart.point("luna").lon - chart.point("sole").lon)


def phase_returns(arc: float, jd0: float, count: int = 13) -> list[float]:
    return _phase_times(arc, jd0, jd0 + 29.6 * count + 2)[:count]


# --- Tema integrato di gruppo ----------------------------------------------
def circular_mean(values: list[float]) -> float:
    x = sum(math.cos(math.radians(v)) for v in values)
    y = sum(math.sin(math.radians(v)) for v in values)
    if abs(x) < 1e-9 and abs(y) < 1e-9:
        return values[0]
    v = math.degrees(math.atan2(y, x)) % 360.0
    return 0.0 if v >= 360.0 - 1e-9 else v    # un valore minuscolo negativo darebbe 360


def composite_group(charts: list[Chart], lat_residence: float, house_system: str,
                    orbs: list[float], minor: bool = False) -> Chart:
    """Tema integrato di piu' persone: posizione media (sul cerchio) dei pianeti
    omonimi e del Medio Cielo; case per la latitudine della residenza comune.
    Con due persone coincide con il metodo di R. Hand."""
    jd = sum(c.jd_ut for c in charts) / len(charts)
    eps = swe.calc_ut(jd, swe.ECL_NUT, 0)[0][0]
    mc = circular_mean([c.mc for c in charts])
    armc = math.degrees(math.atan2(math.sin(math.radians(mc)) * math.cos(math.radians(eps)),
                                   math.cos(math.radians(mc)))) % 360.0
    cusps, ascmc = swe.houses_armc(armc, lat_residence, eps,
                                   HOUSE_SYSTEMS.get(house_system, b"P"))
    cusps = list(cusps)[-12:]
    asc = ascmc[0]
    mean = lambda key: circular_mean([c.point(key).lon for c in charts])
    pts = []
    for p in charts[0].points:
        if not all(any(q.key == p.key for q in c.points) for c in charts):
            continue
        if p.key == "asc":
            lon = asc
        elif p.key == "mc":
            lon = mc
        elif p.key == "fortuna":
            lon = norm(asc + mean("luna") - mean("sole"))
        else:
            lon = mean(p.key)
        pts.append(Point(p.key, p.name, p.abbr, p.glyph, lon, is_angle=p.is_angle,
                         house=house_of(lon, cusps)))
    chart = Chart(jd, lat_residence, 0.0, house_system, pts, cusps, asc, mc)
    chart.aspects = find_aspects(chart, orbs, minor)
    return chart


# --- Effemeridi grafiche (Graphi-Scope) ------------------------------------
def graphic_ephemeris(bodies: list[str], jd0: float, jd1: float, step: float = 1.0
                      ) -> dict[str, list[tuple[float, float]]]:
    n = int((jd1 - jd0) / step) + 1
    return {k: [(jd0 + i * step, lon_speed(k, jd0 + i * step)[0]) for i in range(n)]
            for k in bodies}


# --- Calendario mensile dei transiti ---------------------------------------
def daily_transits(natal: Chart, jd_noon: float, orb: float, bodies: list[str]
                   ) -> list[tuple[str, str, str, float]]:
    """(pianeta di transito, aspetto, punto radicale, scarto) attivi a quell'ora."""
    out = []
    for key in bodies:
        lon = lon_speed(key, jd_noon)[0]
        for nk in ASPECT_POINT_KEYS:
            d = angdiff(lon, natal.point(nk).lon)
            for akey, _n, _a, ang, _m in MAJOR:
                if abs(d - ang) <= orb:
                    out.append((key, akey, nk, abs(d - ang)))
                    break
    return out


# --- Astrocartografia ------------------------------------------------------
def _wrap(lon: float) -> float:
    return (lon + 180.0) % 360.0 - 180.0


def astro_lines(jd: float) -> dict[str, dict]:
    """Per ogni pianeta: longitudine geografica delle linee MC e IC e curve
    ASC / DSC come elenchi di (latitudine, longitudine)."""
    gst = swe.sidtime(jd) * 15.0
    out = {}
    for key in PLANETS:
        eq = swe.calc_ut(jd, BODY_ID[key], swe.FLG_MOSEPH | swe.FLG_EQUATORIAL)[0]
        ra, decl = eq[0], eq[1]
        asc, dsc = [], []
        for lat in range(-66, 67, 1):
            x = -math.tan(math.radians(lat)) * math.tan(math.radians(decl))
            if abs(x) > 1:
                continue
            h = math.degrees(math.acos(x))
            asc.append((lat, _wrap(ra - h - gst)))
            dsc.append((lat, _wrap(ra + h - gst)))
        out[key] = dict(mc=_wrap(ra - gst), ic=_wrap(ra - gst + 180.0), asc=asc, dsc=dsc)
    return out


def lines_near(lines: dict[str, dict], lat: float, lon: float, orb: float = 3.0
               ) -> list[tuple[str, str, float]]:
    """Linee che passano entro `orb` gradi di longitudine dalla localita'."""
    out = []
    for key, d in lines.items():
        for name in ("mc", "ic"):
            dist = abs(_wrap(d[name] - lon))
            if dist <= orb:
                out.append((key, name.upper(), dist))
        for name in ("asc", "dsc"):
            near = [abs(_wrap(lo - lon)) for la, lo in d[name] if abs(la - lat) <= 0.5]
            if near and min(near) <= orb:
                out.append((key, "AS" if name == "asc" else "DS", min(near)))
    out.sort(key=lambda r: r[2])
    return out
