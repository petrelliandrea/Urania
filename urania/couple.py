"""Temi di coppia: Tema Integrato (R. Hand e SpazioTempo) e Tema Comparato."""
from __future__ import annotations

import math
from dataclasses import replace

import swisseph as swe

from .astro import (ASPECT_POINT_KEYS, ASPECTS, ASTEROID_KEYS, CHART_MINORS, HOUSE_SYSTEMS, Aspect,
                    Chart, Point, angdiff, compute_chart, find_aspects, house_of, norm)


def midpoint(a: float, b: float) -> float:
    """Punto di equidistanza piu' vicino tra due longitudini."""
    d = (b - a + 180.0) % 360.0 - 180.0
    return norm(a + d / 2.0)


def composite_hand(a: Chart, b: Chart, lat_residence: float, house_system: str,
                   orbs: list[float], minor: bool = False) -> Chart:
    """Tema Integrato secondo R. Hand: midpoint dei pianeti omonimi; Medio Cielo =
    midpoint dei due MC; da questo il tempo siderale integrato e la domificazione
    per la latitudine della residenza comune."""
    jd = (a.jd_ut + b.jd_ut) / 2.0
    eps = swe.calc_ut(jd, swe.ECL_NUT, 0)[0][0]          # obliquita' vera
    mc = midpoint(a.mc, b.mc)
    armc = math.degrees(math.atan2(math.sin(math.radians(mc)) * math.cos(math.radians(eps)),
                                   math.cos(math.radians(mc)))) % 360.0
    cusps, ascmc = swe.houses_armc(armc, lat_residence, eps,
                                   HOUSE_SYSTEMS.get(house_system, b"P"))
    cusps = list(cusps)[-12:]
    asc = ascmc[0]

    pts = []
    for pa in a.points:
        try:
            pb = b.point(pa.key)
        except StopIteration:
            continue                                        # asteroide assente in uno dei due
        if pa.key == "asc":
            lon = asc
        elif pa.key == "mc":
            lon = mc
        elif pa.key == "fortuna":
            lon = norm(asc + midpoint(a.point("luna").lon, b.point("luna").lon)
                       - midpoint(a.point("sole").lon, b.point("sole").lon))
        else:
            lon = midpoint(pa.lon, pb.lon)
        pts.append(Point(pa.key, pa.name, pa.abbr, pa.glyph, lon, is_angle=pa.is_angle,
                         house=house_of(lon, cusps)))
    chart = Chart(jd, lat_residence, 0.0, house_system, pts, cusps, asc, mc)
    chart.aspects = find_aspects(chart, orbs, minor)
    return chart


def composite_spacetime(a: Chart, b: Chart, house_system: str, true_node: bool,
                        orbs: list[float], minor: bool = False,
                        asteroids: bool = False, chiron_xy: bool | None = None) -> Chart:
    """Tema Integrato SpazioTempo: tema eretto per la data media e per la media
    delle coordinate geografiche delle due nascite."""
    lon = a.lon + ((b.lon - a.lon + 180.0) % 360.0 - 180.0) / 2.0
    return compute_chart((a.jd_ut + b.jd_ut) / 2.0, (a.lat + b.lat) / 2.0, lon,
                         house_system, true_node, orbs, minor, asteroids, chiron_xy)


def synastry_aspects(a: Chart, b: Chart, orbs: list[float], minor: bool = False
                     ) -> list[Aspect]:
    """Aspetti tra i punti del tema A (p1) e quelli del tema B (p2)."""
    keys = ASPECT_POINT_KEYS[:12] + ASTEROID_KEYS + ASPECT_POINT_KEYS[12:]
    pa = [p for k in keys for p in a.points if p.key == k]
    pb = [p for k in keys for p in b.points if p.key == k]
    out = []
    for x in pa:
        for y in pb:
            if x.is_angle and y.is_angle:
                continue
            d = angdiff(x.lon, y.lon)
            best = None
            for (key, name, abbr, ang, major), orb in zip(ASPECTS, orbs):
                if not major and not (minor and key in CHART_MINORS):
                    continue
                dev = abs(d - ang)
                if dev <= orb and (best is None or dev < best[1]):
                    best = ((key, name, abbr, ang, major), dev, orb)
            if best:
                (key, name, abbr, ang, major), dev, orb = best
                out.append(Aspect(x, y, key, name, abbr, ang, d, dev, major, False, orb))
    return out
