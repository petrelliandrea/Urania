"""Integrazione finale: Trutina di Hermes, Spazio Locale, Trans-Analysis,
armoniche per metodo, punti liberi per i transiti."""
from __future__ import annotations

import math
from dataclasses import replace

import swisseph as swe

from .analysis import harmonic_chart
from .astro import ASPECT_POINT_KEYS, Chart, angdiff, compute_chart, norm
from .predict import MAJOR, aspect_targets, crossings, lon_speed, sdiff

GESTATION = 273.0          # dieci rivoluzioni lunari, in giorni


# --- Trutina di Hermes -----------------------------------------------------
def _asc(jd: float, lat: float, lon: float) -> float:
    return swe.houses(jd, lat, lon, b"P")[1][0]


def _conception(jd_birth: float, lat: float, lon: float, on_dsc: bool | None = None
                ) -> tuple[float, float, bool]:
    """Istante del concepimento e scarto residuo. La Luna del concepimento sta
    sull'Ascendente natale oppure, con `on_dsc`, sul Discendente; senza
    indicazione vale la regola classica (Ascendente se la Luna natale e'
    crescente, Discendente se calante). Tra i passaggi della Luna si prende
    quello piu' vicino a 273 giorni prima della nascita.
    Ritorna (jd, ASC del concepimento - Luna natale, Luna crescente)."""
    moon, sun = lon_speed("luna", jd_birth)[0], lon_speed("sole", jd_birth)[0]
    waxing = norm(moon - sun) < 180.0
    if on_dsc is None:
        on_dsc = not waxing
    target = norm(_asc(jd_birth, lat, lon) + (180.0 if on_dsc else 0.0))
    centre = jd_birth - GESTATION
    found = crossings("luna", target, centre - 15, centre + 15)
    jd_c = min(found, key=lambda t: abs(t - centre))
    return jd_c, sdiff(_asc(jd_c, lat, lon), moon), waxing


def _roots(jd_birth: float, lat: float, lon: float, on_dsc: bool, max_minutes: float
           ) -> list[float]:
    """Spostamenti dell'ora di nascita (minuti) che annullano lo scarto."""
    out, prev, step = [], None, 0.25
    n = int(max_minutes / step)
    for i in range(-n, n + 1):
        d = i * step
        g = _conception(jd_birth + d / 1440.0, lat, lon, on_dsc)[1]
        if prev is not None and prev[1] * g < 0 and abs(prev[1] - g) < 180:
            a, b, ga = prev[0], d, prev[1]
            for _ in range(40):
                m = (a + b) / 2
                gm = _conception(jd_birth + m / 1440.0, lat, lon, on_dsc)[1]
                if ga * gm <= 0:
                    b = m
                else:
                    a, ga = m, gm
            out.append((a + b) / 2)
        prev = (d, g)
    return out


def trutina(jd_birth: float, lat: float, lon: float, max_minutes: float = 60.0) -> dict:
    """Concepimento per l'ora data e ora di nascita rettificata: lo spostamento
    piu' piccolo (entro `max_minutes`) che porta l'Ascendente del concepimento
    esattamente sulla Luna di nascita. Come l'originale, prova la Luna del
    concepimento sia sull'Ascendente sia sul Discendente natale e sceglie la
    rettifica minore; `classic` dice se e' quella prevista dalla regola."""
    jd_c, gap, waxing = _conception(jd_birth, lat, lon)
    best = None                                   # (spostamento, on_dsc)
    for on_dsc in (False, True):
        for r in _roots(jd_birth, lat, lon, on_dsc, max_minutes):
            if best is None or abs(r) < abs(best[0]):
                best = (r, on_dsc)
    out = dict(conception=jd_c, gap=gap, waxing=waxing, shift=None, rectified=None,
               rect_conception=None, on_dsc=None, classic=None)
    if best is not None:
        shift, on_dsc = best
        out.update(shift=shift, on_dsc=on_dsc, classic=(on_dsc != waxing),
                   rectified=jd_birth + shift / 1440.0)
        out["rect_conception"] = _conception(out["rectified"], lat, lon, on_dsc)[0]
    return out


# --- Spazio Locale ---------------------------------------------------------
def local_space(chart: Chart) -> list[tuple[object, float, float]]:
    """(punto, azimut da Nord in senso orario, altezza) per pianeti, nodo e Luna Nera."""
    out = []
    for p in chart.points:
        if p.is_angle:
            continue
        az, alt, _ = swe.azalt(chart.jd_ut, swe.ECL2HOR, (chart.lon, chart.lat, 0.0),
                               0.0, 0.0, (p.lon, p.lat, 1.0))
        out.append((p, norm(az + 180.0), alt))
    return out


def direction_line(lat: float, lon: float, azimuth: float, step: float = 2.0
                   ) -> list[tuple[float, float]]:
    """Cerchio massimo che parte dalla localita' nella direzione data: (lat, lon)."""
    la, lo, az = math.radians(lat), math.radians(lon), math.radians(azimuth)
    pts = []
    d = 0.0
    while d <= 180.0:
        dr = math.radians(d)
        la2 = math.asin(math.sin(la) * math.cos(dr) + math.cos(la) * math.sin(dr) * math.cos(az))
        lo2 = lo + math.atan2(math.sin(az) * math.sin(dr) * math.cos(la),
                              math.cos(dr) - math.sin(la) * math.sin(la2))
        pts.append((math.degrees(la2), (math.degrees(lo2) + 180.0) % 360.0 - 180.0))
        d += step
    return pts


# --- Armoniche -------------------------------------------------------------
def harmonic(base: Chart, n: int, method: str, orbs: list[float], minor: bool = False) -> Chart:
    """method: 'classica' (ASC e MC moltiplicati, senza case) oppure 'domificata'
    (dodici case uguali dall'Ascendente di armonica, MC radicale trascurato)."""
    ch = harmonic_chart(base, n, orbs, minor)
    if method == "classica":
        ch.no_houses = True
        ch.house_system = f"Armonica {n}, non domificata"
    else:
        ch.mc = ch.cusps[9]
        for p in ch.points:
            if p.key == "mc":
                p.lon = ch.mc
        ch.house_system = f"Armonica {n}, case uguali"
    return ch


def harmonic_of_age(jd_birth: float, jd_date: float) -> int:
    """Anno di Armonica: il numero e' l'anno di vita in corso (1 fino al primo compleanno)."""
    return max(1, int((jd_date - jd_birth) / 365.2422) + 1)


# --- Trans-Analysis --------------------------------------------------------
def transit_candidates(natal: Chart, jd: float, orb: float = 6.0
                       ) -> list[tuple[str, str, str, float]]:
    """Transiti maggiori in orbita alla data: (pianeta, aspetto, punto radicale, scarto)."""
    out = []
    for key in ("sole", "mercurio", "venere", "marte", "giove", "saturno", "urano", "nettuno",
                "plutone"):
        lon = lon_speed(key, jd)[0]
        for nk in ASPECT_POINT_KEYS:
            d = angdiff(lon, natal.point(nk).lon)
            for akey, _n, _a, ang, _m in MAJOR:
                if abs(d - ang) <= orb:
                    out.append((key, akey, nk, abs(d - ang)))
                    break
    out.sort(key=lambda r: r[3])
    return out


def transit_strength(natal: Chart, item: tuple[str, str, str], orb: float, jd: float) -> float:
    """Efficacia tra 0 e 1: massima all'aspetto esatto, nulla al limite dell'orbita."""
    key, akey, nk = item
    ang = next(a[3] for a in MAJOR if a[0] == akey)
    dev = abs(angdiff(lon_speed(key, jd)[0], natal.point(nk).lon) - ang)
    return max(0.0, 1.0 - dev / orb) if orb > 0 else 0.0


def analysis_curves(natal: Chart, items: list[dict], jd0: float, jd1: float, step: float = 1.0
                    ) -> tuple[list[float], list[list[float]], list[float]]:
    """items: dict(item=(pianeta, aspetto, punto), orb, weight).
    Ritorna (istanti, curva pesata di ogni transito, risultante)."""
    n = int((jd1 - jd0) / step) + 1
    times = [jd0 + i * step for i in range(n)]
    curves = [[it["weight"] * transit_strength(natal, it["item"], it["orb"], t) for t in times]
              for it in items]
    total = [sum(c[i] for c in curves) for i in range(n)]
    return times, curves, total
