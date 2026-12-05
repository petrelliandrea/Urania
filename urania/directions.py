"""Tema Progresso e Direzioni (primarie, secondarie, simboliche)."""
from __future__ import annotations

import math
from dataclasses import dataclass

import swisseph as swe

from .astro import ASPECT_GLYPHS, BODIES, Chart, norm
from .predict import MAJOR, aspect_targets, lon_speed, transits_in_period

YEAR = 365.2422                      # anno tropico in giorni
PLANETS = [b[0] for b in BODIES]     # sole ... plutone
TARGETS = PLANETS + ["asc", "mc"]


@dataclass
class Direction:
    pkey: str            # pianeta che dirige
    akey: str
    skey: str            # punto radicale raggiunto
    age: float           # eta' in anni
    jd_transit: float | None = None    # solo secondarie: istante del transito
    retro: bool = False

    @property
    def glyph(self) -> str:
        return ASPECT_GLYPHS[self.akey]

    def date_jd(self, jd_birth: float) -> float:
        return jd_birth + self.age * YEAR


# --- Tema Progresso --------------------------------------------------------
def progressed_jd(jd_birth: float, jd_target: float, true_sun: bool = False) -> float:
    """Un giorno = un anno: istante delle effemeridi che corrisponde alla data.
    Con `true_sun` i giorni sono giorni solari veri (corretti con l'Equazione
    del Tempo), come nella variante "Sole Vero" dell'originale."""
    jd = jd_birth + (jd_target - jd_birth) / YEAR
    if true_sun:
        jd -= swe.time_equ(jd) - swe.time_equ(jd_birth)
    return jd


# --- Direzioni simboliche: un grado = un anno ------------------------------
def symbolic_directions(natal: Chart, age0: float, age1: float) -> list[Direction]:
    out = []
    for pk in PLANETS:
        plon = natal.point(pk).lon
        for sk in TARGETS:
            slon = natal.point(sk).lon
            for akey, _n, _a, ang, _m in MAJOR:
                if pk == sk and akey == "cong":
                    continue
                for tl in aspect_targets(slon, ang):
                    arc = norm(tl - plon)
                    if age0 <= arc <= age1:
                        out.append(Direction(pk, akey, sk, arc))
    out.sort(key=lambda d: d.age)
    return out


# --- Direzioni secondarie: un giorno = un anno -----------------------------
def secondary_directions(natal: Chart, age0: float, age1: float, moon: bool = False
                         ) -> list[Direction]:
    """Transiti esatti dei giorni successivi alla nascita sui punti radicali."""
    bodies = ["luna"] if moon else [k for k in PLANETS if k != "luna"]
    hits = transits_in_period(natal, natal.jd_ut + age0, natal.jd_ut + age1, bodies, 0.0)
    out = []
    for h in hits:
        if h.nkey not in TARGETS:
            continue
        out.append(Direction(h.tkey, h.akey, h.nkey, h.jd - natal.jd_ut, h.jd,
                             lon_speed(h.tkey, h.jd)[1] < 0))
    return out


# --- Direzioni primarie mondane (Placido) ----------------------------------
def _mundane(armc: float, lat: float, ra: float, decl: float) -> tuple[float, float] | None:
    """Posizione mondana placidiana (0 = Ascendente, 90 = Fondo Cielo, 180 =
    Discendente, 270 = Medio Cielo) e semiarco diurno. None se circumpolare."""
    x = -math.tan(math.radians(lat)) * math.tan(math.radians(decl))
    if abs(x) >= 1:
        return None
    dsa = math.degrees(math.acos(x))
    nsa = 180.0 - dsa
    h = (armc - ra + 180.0) % 360.0 - 180.0       # angolo orario: <0 a est
    md = abs(h)                                   # distanza dal meridiano superiore
    if md <= dsa:                                 # sopra l'orizzonte
        mu = 360.0 - (dsa - md) / dsa * 90.0 if h < 0 else 270.0 - md / dsa * 90.0
    else:                                         # sotto l'orizzonte
        mdn = 180.0 - md
        mu = 90.0 - mdn / nsa * 90.0 if h < 0 else 90.0 + mdn / nsa * 90.0
    return mu % 360.0, dsa


def _arc(mu_p: float, mu_t: float, dsa: float) -> float:
    """Arco di rotazione diurna che porta il pianeta da mu_p a mu_t: ogni
    quadrante vale un semiarco (diurno sopra l'orizzonte, notturno sotto)."""
    nsa = 180.0 - dsa
    remaining = (mu_p - mu_t) % 360.0
    pos, total = mu_p, 0.0
    while remaining > 1e-9:
        if pos <= 1e-12:
            pos = 360.0
        q = math.floor((pos - 1e-12) / 90.0) * 90.0
        step = min(remaining, pos - q)
        total += step / 90.0 * (dsa if pos > 180.0 else nsa)
        pos -= step
        remaining -= step
    return total


def primary_directions(natal: Chart, age0: float, age1: float,
                       extended: bool = False) -> list[Direction]:
    """Direzioni primarie mondane dirette, chiave un grado = un anno: il
    pianeta, trascinato dalla rotazione diurna, raggiunge la posizione mondana
    (o un suo aspetto mondano) di un punto radicale. Come nell'originale,
    Plutone e il Medio Cielo sono considerati solo con `extended`."""
    jd, lat = natal.jd_ut, natal.lat
    armc = swe.houses(jd, lat, natal.lon, b"P")[1][2]
    pos: dict[str, tuple[float, float]] = {}
    for key, _n, _a, _g, body in BODIES:
        if key == "plutone" and not extended:
            continue
        eq = swe.calc_ut(jd, body, swe.FLG_MOSEPH | swe.FLG_EQUATORIAL)[0]
        m = _mundane(armc, lat, eq[0], eq[1])
        if m:
            pos[key] = m
    targets = {k: v[0] for k, v in pos.items()}
    targets["asc"] = 0.0
    if extended:
        targets["mc"] = 270.0
    out = []
    for pk, (mu_p, dsa) in pos.items():
        for sk, mu_s in targets.items():
            for akey, _n, _a, ang, _m in MAJOR:
                if pk == sk and akey == "cong":
                    continue
                for mu_t in aspect_targets(mu_s, ang):
                    arc = _arc(mu_p, mu_t, dsa)
                    if age0 <= arc <= age1:
                        out.append(Direction(pk, akey, sk, arc))
    out.sort(key=lambda d: d.age)
    return out
