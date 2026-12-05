"""X e Y di Lisa Morpurgo.

Lisa Morpurgo ipotizzo' due pianeti oltre Plutone, X (Proserpina) e Y (Eolo).
La scuola morpurghiana li identifica oggi con due corpi transnettuniani scoperti
nel 2005: X = Eris (136199) e Y = Rumina (145451, gia' 2005 RM43). Sono le
posizioni che si annotano a mano sulle stampe dell'originale (nel 1986 X era a
15° e Y a 5° dell'Ariete).

Swiss Ephemeris non li comprende nei suoi file di base; qui le orbite vengono dai
vettori di stato del JPL (Horizons, rispetto al baricentro del sistema solare,
eclittica J2000) presi ogni 50 anni: da un vettore all'altro due corpi cosi'
lontani seguono un'ellisse intorno al baricentro con uno scarto di pochi secondi
d'arco. Verificato con le posizioni apparenti di Horizons: differenza inferiore
al secondo d'arco.
"""
from __future__ import annotations

import math
from functools import lru_cache

import swisseph as swe

# giorno giuliano (TDB), x, y, z [UA], vx, vy, vz [UA/giorno]: 1/1/1650 ... 1/1/2350
ERIS = [
    (2323710.5, -1.049975185745327E+01, 3.489476400822840E+01, 3.321681011722896E+01, -2.084155245184575E-03, -1.804229453156663E-03, -2.273168541587389E-04),
    (2341972.5, -3.477900210547718E+01, -9.561029175140010E+00, 1.225720660031497E+01, -2.035355793351171E-05, -2.641379111662847E-03, -2.052111738240569E-03),
    (2360234.5, -1.137712870734776E+01, -4.110614719181881E+01, -2.566208742527061E+01, 2.035850153035499E-03, -7.017981120318949E-04, -1.703002711918470E-03),
    (2378496.5, 2.599098151264801E+01, -4.137333987410927E+01, -4.706505162281681E+01, 1.907504658838756E-03, 4.906039173518140E-04, -6.985771731762985E-04),
    (2396758.5, 5.622142487938360E+01, -2.754463897076293E+01, -5.340658374220243E+01, 1.388716770974803E-03, 9.501571937795423E-04, -4.527946102243183E-05),
    (2415020.5, 7.661563909355597E+01, -8.486646096712406E+00, -5.008352634263739E+01, 8.470357195488406E-04, 1.102681652107762E-03, 3.811119753472623E-04),
    (2433282.5, 8.726126323970824E+01, 1.176500831529183E+01, -4.029878969117892E+01, 3.211526025340197E-04, 1.093833914549857E-03, 6.724636583741831E-04),
    (2451544.5, 8.838630384442541E+01, 3.076196529862647E+01, -2.609461839942051E+01, -1.981845500636702E-04, 9.681884692086662E-04, 8.688434380115445E-04),
    (2469807.5, 7.996081716283429E+01, 4.641474482070911E+01, -9.086541028827050E+00, -7.275445984582181E-04, 7.241315986328320E-04, 9.783969754715493E-04),
    (2488069.5, 6.166756873193539E+01, 5.624377315896924E+01, 8.968010958254826E+00, -1.280095331207513E-03, 3.190272022984335E-04, 9.752714459277303E-04),
    (2506331.5, 3.315512792790223E+01, 5.642783208758335E+01, 2.528283374127589E+01, -1.836070056908219E-03, -3.599604786765048E-04, 7.600979090721661E-04),
    (2524593.5, -4.059211982638831E+00, 3.999892915176812E+01, 3.355296629599435E+01, -2.134935403769155E-03, -1.546227459657656E-03, 2.741430424715495E-06),
    (2542855.5, -3.386089095960961E+01, -1.335430750703614E+00, 1.815960227519496E+01, -5.789327925316683E-04, -2.730122899436304E-03, -1.804782916474711E-03),
    (2561117.5, -1.743160009438138E+01, -3.848402010634712E+01, -2.018464273713456E+01, 1.918841326227846E-03, -1.022094078531792E-03, -1.886877732244202E-03),
    (2579379.5, 2.005555511405536E+01, -4.267190084865900E+01, -4.471560950898030E+01, 1.978408020485853E-03, 3.609864220003350E-04, -8.398314036525388E-04),
]
RUMINA = [
    (2323710.5, -7.716866680327573E+01, -1.144385887010377E+02, 3.629728494381148E+01, 7.560248106974667E-04, -3.500652231097767E-04, -4.310425820293313E-04),
    (2341972.5, -6.208862744299470E+01, -1.187822156335738E+02, 2.783480915156069E+01, 8.933939217851284E-04, -1.193971832167218E-04, -4.942741557101991E-04),
    (2360234.5, -4.462107629431137E+01, -1.185230543171984E+02, 1.830378920745787E+01, 1.017000276451586E-03, 1.569989108462620E-04, -5.476412039405778E-04),
    (2378496.5, -2.506589414817308E+01, -1.126257111820569E+02, 7.921176700089643E+00, 1.120092895202366E-03, 5.034250836795857E-04, -5.862088147456997E-04),
    (2396758.5, -3.963548192226140E+00, -9.944001730555892E+01, -2.933108489548363E+00, 1.180209569275131E-03, 9.656548649898181E-04, -5.953549786606222E-04),
    (2415020.5, 1.733888467280089E+01, -7.609966583198946E+01, -1.337602813292663E+01, 1.118787083399700E-03, 1.637533468310469E-03, -5.273434256045564E-04),
    (2433282.5, 3.423539343861619E+01, -3.731521664626782E+01, -2.061953251604257E+01, 5.814961270404061E-04, 2.682434811289882E-03, -1.801730695809677E-04),
    (2451544.5, 2.642894079589542E+01, 1.921546319975513E+01, -1.345478275118063E+01, -1.877608877414722E-03, 2.930738679056519E-03, 1.176258511727562E-03),
    (2469807.5, -2.132978063779785E+01, 4.277543965858946E+01, 1.384893370959354E+01, -2.578814814870312E-03, -1.512660704772105E-04, 1.401274959843264E-03),
    (2488069.5, -5.968369377485642E+01, 2.925715500388992E+01, 3.411130993976810E+01, -1.658542970058514E-03, -1.089258647841419E-03, 8.502967162313394E-04),
    (2506331.5, -8.381231342135438E+01, 7.261466642088600E+00, 4.616581261930290E+01, -1.027378388866237E-03, -1.265630331696421E-03, 4.963800783214218E-04),
    (2524593.5, -9.838758800890611E+01, -1.585913685697924E+01, 5.294276070751042E+01, -5.924872713122697E-04, -1.249465158776514E-03, 2.595919336310477E-04),
    (2542855.5, -1.061079952431043E+02, -3.797482672841995E+01, 5.602589622932084E+01, -2.666966892767357E-04, -1.165448172092066E-03, 8.589806393782909E-05),
    (2561117.5, -1.085227673322503E+02, -5.823620302462724E+01, 5.630529873442299E+01, -6.318475731747628E-06, -1.049581764418361E-03, -5.042159805280800E-05),
    (2579379.5, -1.065935953617021E+02, -7.618931302867392E+01, 5.432972008404024E+01, 2.118918214730436E-04, -9.136728181625235E-04, -1.626717254081831E-04),
]

# chiave, nome, sigla, glifo, tabella
BODIES = [
    ("x", "X Proserpina", "X", "X", ERIS),
    ("y", "Y Eolo", "Y", "Y", RUMINA),
]
KEYS = [b[0] for b in BODIES]

# fuori da questo intervallo (le tabelle piu' 50 anni per parte) la posizione non e'
# piu' affidabile al primo d'arco e il corpo viene dato per non calcolabile
JD_MIN, JD_MAX = ERIS[0][0] - 18262.0, ERIS[-1][0] + 18262.0     # 1600 - 2400

# masse dei pianeti in masse solari: servono per il baricentro del sistema solare
MASSES = {swe.MERCURY: 1 / 6023600.0, swe.VENUS: 1 / 408523.71, swe.EARTH: 1 / 328900.56,
          swe.MARS: 1 / 3098708.0, swe.JUPITER: 1 / 1047.3486, swe.SATURN: 1 / 3497.898,
          swe.URANUS: 1 / 22902.98, swe.NEPTUNE: 1 / 19412.24}
TOTAL_MASS = 1.0 + sum(MASSES.values())
MU = 0.01720209895 ** 2 * TOTAL_MASS          # costante di Gauss, UA^3 / giorno^2
LIGHT = 173.1446326847                        # velocita' della luce, UA / giorno
_HELIO = (swe.FLG_MOSEPH | swe.FLG_HELCTR | swe.FLG_J2000 | swe.FLG_XYZ | swe.FLG_TRUEPOS
          | swe.FLG_NOABERR | swe.FLG_NOGDEFL)


def _stumpff(z: float) -> tuple[float, float]:
    if z > 1e-6:
        s = math.sqrt(z)
        return (1 - math.cos(s)) / z, (s - math.sin(s)) / (s * z)
    if z < -1e-6:
        s = math.sqrt(-z)
        return (math.cosh(s) - 1) / -z, (math.sinh(s) - s) / (s * -z)
    return 0.5 - z / 24, 1 / 6 - z / 120


def kepler(state, dt: float) -> list[float]:
    """Posizione dopo `dt` giorni lungo l'orbita a due corpi che passa per lo stato
    (x, y, z, vx, vy, vz): equazione di Keplero nelle variabili universali."""
    r0, v0 = state[:3], state[3:]
    rn = math.sqrt(sum(c * c for c in r0))
    vr = sum(a * b for a, b in zip(r0, v0)) / rn
    alpha = 2 / rn - sum(c * c for c in v0) / MU
    sm = math.sqrt(MU)
    chi = sm * abs(alpha) * dt
    for _ in range(60):
        z = alpha * chi * chi
        c, s = _stumpff(z)
        f = rn * vr / sm * chi * chi * c + (1 - alpha * rn) * chi ** 3 * s + rn * chi - sm * dt
        df = rn * vr / sm * chi * (1 - z * s) + (1 - alpha * rn) * chi * chi * c + rn
        step = f / df
        chi -= step
        if abs(step) < 1e-12:
            break
    c, s = _stumpff(alpha * chi * chi)
    fg = 1 - chi * chi / rn * c
    gg = dt - chi ** 3 / sm * s
    return [fg * a + gg * b for a, b in zip(r0, v0)]


def barycentric(table, jd_tt: float) -> list[float]:
    """Posizione rispetto al baricentro (eclittica J2000): dai due vettori di stato
    vicini, in avanti dal primo e all'indietro dal secondo, mescolati con continuita'."""
    step = table[1][0] - table[0][0]
    i = int((jd_tt - table[0][0]) // step)
    if i < 0:
        return kepler(table[0][1:], jd_tt - table[0][0])
    if i >= len(table) - 1:
        return kepler(table[-1][1:], jd_tt - table[-1][0])
    a, b = table[i], table[i + 1]
    w = (jd_tt - a[0]) / (b[0] - a[0])
    w = w * w * (3 - 2 * w)
    pa, pb = kepler(a[1:], jd_tt - a[0]), kepler(b[1:], jd_tt - b[0])
    return [(1 - w) * x + w * y for x, y in zip(pa, pb)]


@lru_cache(maxsize=64)
def _earth(jd_tt: float) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Terra rispetto al baricentro (eclittica J2000) e sua velocita'. Le effemeridi
    di Moshier sono eliocentriche: il Sole si sposta di quanto lo tirano i pianeti."""
    sun = [0.0, 0.0, 0.0]
    for body, mass in MASSES.items():
        xx = swe.calc(jd_tt, body, _HELIO)[0]
        for k in range(3):
            sun[k] -= mass * xx[k] / TOTAL_MASS
    e = swe.calc(jd_tt, swe.EARTH, _HELIO | swe.FLG_SPEED)[0]
    return tuple(e[k] + sun[k] for k in range(3)), tuple(e[3:6])


def _of_date(v, jd_tt: float, eps_mean: float) -> list[float]:
    """Dall'eclittica J2000 all'eclittica media della data (precessione IAU 1976)."""
    t = (jd_tt - 2451545.0) / 36525.0
    asec = math.radians(1 / 3600.0)
    zeta = (2306.2181 * t + 0.30188 * t * t + 0.017998 * t ** 3) * asec
    zed = (2306.2181 * t + 1.09468 * t * t + 0.018203 * t ** 3) * asec
    theta = (2004.3109 * t - 0.42665 * t * t - 0.041833 * t ** 3) * asec
    e0, eps = math.radians(23.4392911111), math.radians(eps_mean)
    x, y, z = v
    y, z = y * math.cos(e0) - z * math.sin(e0), y * math.sin(e0) + z * math.cos(e0)
    x, y = x * math.cos(zeta) - y * math.sin(zeta), x * math.sin(zeta) + y * math.cos(zeta)
    x, z = x * math.cos(theta) - z * math.sin(theta), x * math.sin(theta) + z * math.cos(theta)
    x, y = x * math.cos(zed) - y * math.sin(zed), x * math.sin(zed) + y * math.cos(zed)
    y, z = y * math.cos(eps) + z * math.sin(eps), -y * math.sin(eps) + z * math.cos(eps)
    return [x, y, z]


def _lon_lat(table, jd_ut: float) -> tuple[float, float]:
    jd_tt = jd_ut + swe.deltat(jd_ut)
    earth, speed = _earth(jd_tt)
    wait = 0.0
    for _ in range(3):                         # la luce impiega una decina di ore
        b = barycentric(table, jd_tt - wait)
        g = [b[k] - earth[k] for k in range(3)]
        dist = math.sqrt(sum(c * c for c in g))
        wait = dist / LIGHT
    u = [g[k] / dist + speed[k] / LIGHT for k in range(3)]       # aberrazione annua
    nut = swe.calc(jd_tt, swe.ECL_NUT)[0]      # obliquita' vera e media, nutazione
    x, y, z = _of_date(u, jd_tt, nut[1])
    return (math.degrees(math.atan2(y, x)) + nut[2]) % 360.0, \
        math.degrees(math.atan2(z, math.hypot(x, y)))


def position(key: str, jd_ut: float) -> tuple[float, float, float]:
    """Longitudine e latitudine geocentriche apparenti (eclittica della data, come
    gli altri corpi) e moto giornaliero in longitudine. ValueError fuori intervallo."""
    if not JD_MIN <= jd_ut <= JD_MAX:
        raise ValueError("data fuori dall'intervallo di X e Y")
    table = next(b[4] for b in BODIES if b[0] == key)
    lon, lat = _lon_lat(table, jd_ut)
    before, after = _lon_lat(table, jd_ut - 0.5)[0], _lon_lat(table, jd_ut + 0.5)[0]
    return lon, lat, (after - before + 180.0) % 360.0 - 180.0
