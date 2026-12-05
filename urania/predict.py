"""Rivoluzioni planetarie e transiti: ricerca del momento in cui un pianeta
raggiunge un punto zodiacale ("ricerca inversa") e durata dei transiti."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from zoneinfo import ZoneInfo

import swisseph as swe

from .astro import (ASPECT_GLYPHS, ASPECT_POINT_KEYS, ASPECTS, BODIES, Aspect, Chart,
                    angdiff, mean_node, norm)

FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED
BODY_ID = {key: body for key, _n, _a, _g, body in BODIES}
BODY_ID["nodo"] = swe.MEAN_NODE
BODY_INFO = {key: (name, abbr, glyph) for key, name, abbr, glyph, _b in BODIES}
BODY_INFO["nodo"] = ("Nodo Lunare", "NODO", "☊")

# passo di campionamento in giorni: abbastanza fitto da non saltare un passaggio
STEP = {"luna": 0.25, "sole": 1.0, "mercurio": 0.5, "venere": 1.0, "marte": 1.0}
DEFAULT_STEP = 2.0

MAJOR = [a for a in ASPECTS if a[4]]          # (key, nome, sigla, angolo, True)
GREG_START_JD = 2299160.5                      # 15 ottobre 1582


def lon_speed(key: str, jd: float) -> tuple[float, float]:
    if key == "nodo":
        return mean_node(jd)
    xx = swe.calc_ut(jd, BODY_ID[key], FLAGS)[0]
    return xx[0], xx[3]


def sdiff(a: float, b: float) -> float:
    """Differenza angolare con segno, tra -180 e +180."""
    return (a - b + 180.0) % 360.0 - 180.0


def year_start(year: int) -> float:
    return swe.julday(year, 1, 1, 0.0, swe.GREG_CAL if year >= 1583 else swe.JUL_CAL)


def _refine(key: str, target: float, a: float, b: float, fa: float) -> float:
    for _ in range(45):
        m = (a + b) / 2
        fm = sdiff(lon_speed(key, m)[0], target)
        if fa * fm <= 0:
            b = m
        else:
            a, fa = m, fm
    return (a + b) / 2


def crossings(key: str, target: float, jd0: float, jd1: float) -> list[float]:
    """Istanti (JD UT) tra jd0 e jd1 in cui il corpo passa sulla longitudine data.
    Tiene conto dei passaggi multipli dovuti alla retrogradazione."""
    step = STEP.get(key, DEFAULT_STEP)
    out = []
    t, f = jd0, sdiff(lon_speed(key, jd0)[0], target)
    while t < jd1:
        t2 = min(t + step, jd1)
        f2 = sdiff(lon_speed(key, t2)[0], target)
        if f == 0.0:
            out.append(t)
        elif f * f2 < 0 and abs(f - f2) < 180.0:   # vero passaggio, non il salto a 180
            out.append(_refine(key, target, t, t2, f))
        t, f = t2, f2
    return out


def orb_window(key: str, target: float, orb: float, jd_exact: float
               ) -> tuple[float | None, float | None]:
    """Inizio e fine del periodo in cui il corpo resta entro l'orbita dal punto."""
    speed = abs(lon_speed(key, jd_exact)[1])
    step = min(3.0, max(0.02, orb / max(speed, 0.02) / 4))

    def edge(direction: int) -> float | None:
        t = jd_exact
        for _ in range(6000):
            t2 = t + direction * step
            if abs(sdiff(lon_speed(key, t2)[0], target)) > orb:
                a, b = t, t2                       # a dentro l'orbita, b fuori
                for _ in range(30):
                    m = (a + b) / 2
                    if abs(sdiff(lon_speed(key, m)[0], target)) > orb:
                        b = m
                    else:
                        a = m
                return (a + b) / 2
            t = t2
        return None

    return edge(-1), edge(+1)


# --- rivoluzioni -----------------------------------------------------------
def solar_return(natal_lon: float, year: int, month: int, day: int) -> float | None:
    cal = swe.GREG_CAL if year >= 1583 else swe.JUL_CAL
    mid = swe.julday(year, month, min(day, 28), 12.0, cal)
    found = crossings("sole", natal_lon, mid - 6, mid + 6)
    return found[0] if found else None


def returns_in_year(key: str, natal_lon: float, year: int) -> list[float]:
    """Tutti i ritorni del corpo sulla posizione natale nell'anno indicato."""
    return crossings(key, natal_lon, year_start(year), year_start(year + 1))


# --- transiti --------------------------------------------------------------
def aspect_targets(lon: float, angle: float) -> list[float]:
    if angle in (0.0, 180.0):
        return [norm(lon + angle)]
    return [norm(lon + angle), norm(lon - angle)]


def cross_aspects(transit: Chart, natal: Chart, orb: float) -> list[Aspect]:
    """Aspetti maggiori tra i pianeti di transito e i punti del tema radicale."""
    out = []
    for key in BODY_ID:
        tp = transit.point(key)
        for nk in ASPECT_POINT_KEYS:
            np_ = natal.point(nk)
            d = angdiff(tp.lon, np_.lon)
            for akey, name, abbr, ang, _major in MAJOR:
                dev = abs(d - ang)
                if dev <= orb:
                    d2 = angdiff(tp.lon + tp.speed * 0.01, np_.lon)
                    out.append(Aspect(tp, np_, akey, name, abbr, ang, d, dev, True,
                                      abs(d2 - ang) < dev, orb))
                    break
    return out


@dataclass
class TransitHit:
    tkey: str
    nkey: str
    nname: str
    akey: str
    aname: str
    jd: float                    # momento esatto
    jd_start: float | None = None
    jd_end: float | None = None

    @property
    def tname(self) -> str:
        return BODY_INFO[self.tkey][0]

    @property
    def glyph(self) -> str:
        return ASPECT_GLYPHS[self.akey]


def transits_in_period(natal: Chart, jd0: float, jd1: float, bodies: list[str],
                       orb: float, extra: list[tuple[float, str]] | None = None
                       ) -> list[TransitHit]:
    """Transiti esatti (aspetti maggiori) dei corpi indicati sui punti radicali."""
    hits = []
    targets = []
    for nk in ASPECT_POINT_KEYS:
        np_ = natal.point(nk)
        for akey, name, _abbr, ang, _m in MAJOR:
            for tl in aspect_targets(np_.lon, ang):
                targets.append((tl, nk, np_.name, akey, name))
    for lon, label in (extra or []):          # punti zodiacali scelti al momento
        for akey, name, _abbr, ang, _m in MAJOR:
            for tl in aspect_targets(lon, ang):
                targets.append((tl, label, label, akey, name))
    for key in bodies:
        step = STEP.get(key, DEFAULT_STEP)
        n = int((jd1 - jd0) / step) + 1
        times = [min(jd0 + i * step, jd1) for i in range(n + 1)]
        lons = [lon_speed(key, t)[0] for t in times]
        for tl, nk, nname, akey, aname in targets:
            if key == nk and akey != "cong" and key == "nodo":
                continue
            f = sdiff(lons[0], tl)
            for i in range(1, len(times)):
                f2 = sdiff(lons[i], tl)
                if f * f2 < 0 and abs(f - f2) < 180.0:
                    jd = _refine(key, tl, times[i - 1], times[i], f)
                    start, end = orb_window(key, tl, orb, jd) if orb > 0 else (None, None)
                    hits.append(TransitHit(key, nk, nname, akey, aname, jd, start, end))
                f = f2
    hits.sort(key=lambda h: h.jd)
    return hits


def search_transits(key: str, targets: list[float], jd_start: float, forward: bool,
                    count: int, orb: float = 0.0) -> list[TransitHit]:
    """Prossimi (o precedenti) passaggi esatti del corpo sui punti indicati."""
    chunk = {"luna": 30.0, "sole": 400.0, "mercurio": 400.0, "venere": 400.0,
             "marte": 800.0}.get(key, 4000.0)
    found: list[tuple[float, float]] = []
    a = jd_start
    for _ in range(80):
        lo, hi = (a, a + chunk) if forward else (a - chunk, a)
        for tl in targets:
            found += [(jd, tl) for jd in crossings(key, tl, lo, hi)]
        a = hi if forward else lo
        if len(found) >= count:
            break
    found.sort(reverse=not forward)
    out = []
    for jd, tl in found[:count]:
        start, end = orb_window(key, tl, orb, jd) if orb > 0 else (None, None)
        out.append(TransitHit(key, "", "", "cong", "", jd, start, end))
    return out


# --- date ------------------------------------------------------------------
def jd_to_local(jd: float, tz_name: str, lon: float
                ) -> tuple[int, int, int, int, int, float, str]:
    """JD (UT) -> (anno, mese, giorno, ora, minuto, scostamento UTC, calendario)
    nell'ora civile del fuso indicato; senza fuso, o prima del calendario
    gregoriano, usa il tempo medio locale della longitudine."""
    if tz_name and jd >= GREG_START_JD:
        y, m, d, h = swe.revjul(jd, swe.GREG_CAL)
        try:
            utc = dt.datetime(y, m, d, tzinfo=dt.timezone.utc) + dt.timedelta(
                minutes=round(h * 60))
            loc = utc.astimezone(ZoneInfo(tz_name))
            return (loc.year, loc.month, loc.day, loc.hour, loc.minute,
                    loc.utcoffset().total_seconds() / 3600.0, "GR")
        except Exception:
            pass
    off = lon / 15.0
    jl = round((jd + off / 24.0) * 1440.0) / 1440.0
    greg = jl >= GREG_START_JD
    y, m, d, h = swe.revjul(jl, swe.GREG_CAL if greg else swe.JUL_CAL)
    mins = int(round(h * 60))
    return y, m, d, mins // 60 % 24, mins % 60, off, "GR" if greg else "GI"


def format_jd(jd: float | None, tz_name: str, lon: float, time: bool = True) -> str:
    if jd is None:
        return "—"
    y, m, d, h, mi, _off, _cal = jd_to_local(jd, tz_name, lon)
    return f"{d:02d}/{m:02d}/{y:04d}" + (f" {h:02d}:{mi:02d}" if time else "")


def local_to_jd(y: int, m: int, d: int, h: int, mi: int, tz_name: str, lon: float) -> float:
    """Ora civile del fuso -> JD (UT)."""
    try:
        off = dt.datetime(y, m, d, h, mi, tzinfo=ZoneInfo(tz_name)).utcoffset()
        offset = off.total_seconds() / 3600.0
    except Exception:
        offset = lon / 15.0
    return swe.julday(y, m, d, h + mi / 60.0 - offset, swe.GREG_CAL)
