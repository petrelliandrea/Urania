"""Disegno del grafico zodiacale (ruota del tema)."""
from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QEvent, QMarginsF, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QFontMetricsF, QGuiApplication,
                           QPageLayout, QPageSize, QPainter, QPdfWriter, QPen, QPolygonF)
from PySide6.QtWidgets import QPushButton, QWidget

from .astro import ASTEROID_KEYS, SIGN_GLYPHS, Chart, norm, split_lon

URANIA_FONT = "Urania Simboli"           # quintile e biquintile, disegnati da noi
SYMBOL_FONTS = ["Apple Symbols", "Segoe UI Symbol", "Noto Sans Symbols2",
                "Noto Sans Symbols", "DejaVu Sans", URANIA_FONT]
_urania_font_loaded = False


def load_symbol_font() -> None:
    """Registra il carattere con i simboli che i sistemi non hanno.
    Serve un'applicazione Qt gia' creata; si puo' chiamare piu' volte."""
    global _urania_font_loaded
    if _urania_font_loaded or QGuiApplication.instance() is None:
        return
    path = Path(__file__).parent / "data" / "UraniaSimboli.ttf"
    _urania_font_loaded = QFontDatabase.addApplicationFont(str(path)) >= 0


THEMES = {
    "light": dict(bg="#ffffff", fg="#1c1c1e", dim="#8e8e93", ring="#f2f2f7",
                  elements=["#c0392b", "#2e7d32", "#b8860b", "#1565c0"],
                  hard="#d0342c", soft="#1f6fd6", conj="#2e7d32", minor="#9a9aa0"),
    "dark": dict(bg="#111114", fg="#f2f2f7", dim="#8e8e93", ring="#1e1e24",
                 elements=["#ff6b5e", "#5fd068", "#ffd60a", "#5ab0ff"],
                 hard="#ff5a4f", soft="#4da3ff", conj="#5fd068", minor="#6c6c72"),
}
ASPECT_STYLE = {"cong": "conj", "opp": "hard", "quad": "hard", "trig": "soft", "sest": "soft",
                "squad": "hard", "sesq": "hard"}
# numeri delle case come nell'originale: romani per le angolari, arabi per le altre
HOUSE_LABELS = ["I", "2", "3", "IV", "5", "6", "VII", "8", "9", "X", "11", "12"]


def spread_line(xs: list[float], min_sep: float) -> list[float]:
    """Punti in ordine crescente portati ad almeno `min_sep` l'uno dall'altro,
    spostandoli il meno possibile: gruppi a distanza minima, ognuno centrato sui
    suoi punti, e due gruppi che si toccano si fondono (cosi' anche cinque pianeti
    nello stesso grado si distanziano tutti)."""
    groups: list[list[float]] = []            # [primo indice, quanti, posizione del primo]
    for i, v in enumerate(xs):
        groups.append([i, 1, v])
        while len(groups) > 1:
            a, b = groups[-2], groups[-1]
            if a[2] + a[1] * min_sep <= b[2] + 1e-9:
                break
            count = a[1] + b[1]
            groups[-2:] = [[a[0], count,
                            (a[2] * a[1] + (b[2] - a[1] * min_sep) * b[1]) / count]]
    out = [0.0] * len(xs)
    for first, count, start in groups:
        for j in range(int(count)):
            out[int(first) + j] = start + j * min_sep
    return out


def spread_between(xs: list[float], lo: float, hi: float, min_sep: float) -> list[float] | None:
    """Come spread_line ma senza uscire da [lo, hi]; None se non ci stanno."""
    if not xs:
        return []
    if lo > hi or (len(xs) - 1) * min_sep > hi - lo + 1e-9:
        return None
    pos = spread_line(xs, min_sep)
    pos[-1] = min(pos[-1], hi)
    for i in range(len(pos) - 2, -1, -1):
        pos[i] = min(pos[i], pos[i + 1] - min_sep)
    pos[0] = max(pos[0], lo)
    for i in range(1, len(pos)):
        pos[i] = max(pos[i], pos[i - 1] + min_sep)
    return pos


def spread_angles(lons: list[float], min_sep: float) -> list[float]:
    """Allontana le etichette troppo vicine mantenendo l'ordine zodiacale."""
    n = len(lons)
    if n < 2:
        return list(lons)
    min_sep = min(min_sep, 360.0 / n * 0.95)
    order = sorted(range(n), key=lambda i: lons[i] % 360.0)
    srt = [lons[i] % 360.0 for i in order]
    # si "apre" il cerchio nel vuoto piu' grande, cosi' nessun gruppo sta a cavallo
    cut = (max(range(n), key=lambda k: (srt[(k + 1) % n] - srt[k]) % 360.0) + 1) % n
    base = srt[cut]
    x = [(srt[(cut + k) % n] - base) % 360.0 for k in range(n)]
    out = [0.0] * n
    for k, v in enumerate(spread_line(x, min_sep)):
        out[order[(cut + k) % n]] = (base + v) % 360.0
    return out


def draw_chart(p: QPainter, rect: QRectF, chart: Chart | None, lines: list[str],
               theme: str = "light", outer: Chart | None = None,
               cross: list | None = None, cusp_labels: bool = False,
               opts: dict | None = None, radix: Chart | None = None) -> None:
    """Disegna la ruota. Con `outer` aggiunge all'esterno i pianeti di un secondo
    tema (transiti) e traccia gli aspetti `cross` al posto di quelli natali.
    Con `radix` (rivoluzioni) aggiunge, dentro l'anello delle case, un secondo
    anello con la domificazione del tema di nascita, come nell'originale.

    `opts["label_scale"]` (1 = normale) rimpicciolisce simboli, scritte e spessori
    rispetto alla ruota: lo usa lo zoom, dove `rect` e' piu' grande della finestra,
    cosi' ingrandendo i pianeti vicini si staccano invece di restare sovrapposti."""
    t = THEMES[theme]
    opts = opts or {}
    fg, dim = QColor(t["fg"]), QColor(t["dim"])
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.fillRect(rect, QColor(t["bg"]))

    # se l'area non e' abbastanza larga per l'intestazione nell'angolo,
    # le riserva una fascia in alto e disegna la ruota sotto
    full = QRectF(rect)
    side = min(rect.width(), rect.height())
    if chart is not None and lines and rect.width() - rect.height() < side * 0.25:
        band = min(rect.width(), rect.height() / 1.13) * 0.13
        rect = QRectF(rect.left(), rect.top() + band, rect.width(), rect.height() - band)
        side = min(rect.width(), rect.height())
    unit = side / 100.0
    ls = float(opts.get("label_scale", 1.0))
    lu = unit * ls                       # unita' di simboli, scritte e spessori

    text_font = QFont(p.font())
    text_font.setPixelSize(max(9, int(lu * 2.3)))

    if chart is None:
        p.setPen(dim)
        p.setFont(text_font)
        p.drawText(rect, Qt.AlignCenter, "Seleziona un soggetto dall'archivio")
        return

    cx, cy = rect.center().x(), rect.center().y()
    cusp_labels = cusp_labels and outer is None
    R = side / 2 - unit * (18 if outer is not None else 13 if cusp_labels else 7)
    lab_off = lu * (12.0 if outer is not None else 6.4 if cusp_labels else 0.0)
    transit_col = QColor("#ffb454" if theme == "dark" else "#b45309")
    r_zin, r_pl, r_h, r_in = R * 0.86, R * 0.77, R * 0.545, R * 0.47
    if outer is not None:
        radix = None
    r_asp = R * 0.395 if radix is not None else r_in      # dove arrivano le linee degli aspetti

    def pt(lon: float, r: float) -> QPointF:
        a = math.radians(180.0 + lon - chart.asc)
        return QPointF(cx + r * math.cos(a), cy - r * math.sin(a))

    def centered(text: str, c: QPointF, color: QColor, font: QFont) -> None:
        p.setFont(font)
        p.setPen(color)
        h = font.pixelSize() * 3
        p.drawText(QRectF(c.x() - h, c.y() - h / 2, 2 * h, h), Qt.AlignCenter, text)

    def sym(px: float, bold=False) -> QFont:
        f = QFont()
        f.setFamilies(SYMBOL_FONTS)
        f.setPixelSize(max(8, int(px)))
        f.setBold(bold)
        return f

    # --- fascia zodiacale -------------------------------------------------
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(t["ring"]))
    p.drawEllipse(QPointF(cx, cy), R, R)
    p.setBrush(QColor(t["bg"]))
    p.drawEllipse(QPointF(cx, cy), r_zin, r_zin)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(fg, lu * 0.22))
    for r in (R, r_zin, r_in):
        p.drawEllipse(QPointF(cx, cy), r, r)
    p.setPen(QPen(dim, lu * 0.12))
    p.drawEllipse(QPointF(cx, cy), r_h, r_h)
    for i in range(12):
        p.setPen(QPen(fg, lu * 0.22))
        p.drawLine(pt(i * 30, r_zin), pt(i * 30, R))
        centered(SIGN_GLYPHS[i], pt(i * 30 + 15, (R + r_zin) / 2),
                 QColor(t["elements"][i % 4]), sym(lu * 4.6))
    p.setPen(QPen(dim, lu * 0.12))
    for d in range(360):
        ln = unit * (1.6 if d % 10 == 0 else 1.1 if d % 5 == 0 else 0.6)
        p.drawLine(pt(d, r_zin), pt(d, r_zin - ln))

    # --- case --------------------------------------------------------------
    num_font = QFont(text_font)
    num_font.setPixelSize(max(7, int(lu * 1.9)))
    for i, cusp in enumerate([] if getattr(chart, "no_houses", False) else chart.cusps):
        angular = i in (0, 3, 6, 9)
        p.setPen(QPen(fg if angular else dim, lu * (0.38 if angular else 0.15)))
        p.drawLine(pt(cusp, r_in), pt(cusp, r_zin))
        nxt = chart.cusps[(i + 1) % 12]
        mid = cusp + norm(nxt - cusp) / 2
        centered(HOUSE_LABELS[i], pt(mid, (r_in + r_h) / 2), fg if angular else dim, num_font)
    if radix is not None:        # domificazione radix sul cerchio interno
        p.setPen(QPen(fg, lu * 0.22))
        p.drawEllipse(QPointF(cx, cy), r_asp, r_asp)
        for i, cusp in enumerate(radix.cusps):
            angular = i in (0, 3, 6, 9)
            p.setPen(QPen(fg if angular else dim, lu * (0.3 if angular else 0.15)))
            p.drawLine(pt(cusp, r_asp), pt(cusp, r_in))
            mid = cusp + norm(radix.cusps[(i + 1) % 12] - cusp) / 2
            centered(HOUSE_LABELS[i], pt(mid, (r_asp + r_in) / 2), fg if angular else dim,
                     num_font)
    if cusp_labels:   # punto rosso e gradi di ogni cuspide all'esterno della fascia
        cusp_font = QFont(text_font)
        cusp_font.setPixelSize(max(7, int(lu * 1.5)))
        for cusp in chart.cusps:
            _s, cdeg, cmin = split_lon(cusp)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["hard"]))
            p.drawEllipse(pt(cusp, R), lu * 0.55, lu * 0.55)
            p.setBrush(Qt.NoBrush)
            centered(f"{cdeg:02d}°{cmin:02d}'", pt(cusp, R + unit * 4.6),
                     fg, cusp_font)
    lab_font = QFont(text_font)
    lab_font.setBold(True)
    for label, lon in (("AS", chart.asc), ("DS", chart.asc + 180),
                       ("MC", chart.mc), ("IC", chart.mc + 180)):
        p.setPen(QPen(fg, lu * 0.38))
        p.drawLine(pt(lon, R), pt(lon, R + unit * 1.6))
        centered(label, pt(lon, R + unit * 1.6 + lu * 2.0 + lab_off), fg, lab_font)
    p.setBrush(Qt.NoBrush)

    # --- aspetti -----------------------------------------------------------
    # quali linee: "pianeti" (tra pianeti), "tutti" (anche asteroidi, X e Y),
    # "maggiori" (solo aspetti maggiori: pianeti, Nodo, Chirone, X e Y), "nessuno"
    show = opts.get("aspect_set", "pianeti")
    hidden = set(ASTEROID_KEYS) - ({"chirone", "x", "y"} if show == "maggiori" else set())
    for a in (cross if outer is not None and cross is not None else chart.aspects):
        if show == "nessuno":
            break
        if a.key == "cong" or ((a.p1.is_angle or a.p2.is_angle)
                               and not opts.get("angle_aspects", False)):
            continue
        # gli aspetti degli asteroidi restano in tabella; nel grafico solo a richiesta
        if show != "tutti" and (a.p1.key in hidden or a.p2.key in hidden):
            continue
        if show == "maggiori" and not a.major:
            continue
        style = ASPECT_STYLE.get(a.key, "minor")
        col = QColor(t[style])
        col.setAlphaF(max(0.35, 1.0 - a.orb / 12.0))
        pen = QPen(col, lu * (0.28 if a.major else 0.18))
        if not a.major:
            pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.drawLine(pt(a.p1.lon, r_asp), pt(a.p2.lon, r_asp))

    # --- pianeti -----------------------------------------------------------
    pts = [q for q in chart.points if not q.is_angle]
    shown = spread_angles([q.lon for q in pts], (8.0 if len(pts) <= 12 else 6.5) * ls)
    deg_font = QFont(text_font)
    deg_font.setPixelSize(max(7, int(lu * 1.6)))

    # I gradi dei pianeti stanno nella fascia dei segni, all'altezza del pianeta, come
    # li scriveva a mano chi usava le stampe dell'originale: l'interno resta sgombro.
    # Ogni scritta resta nello spicchio del proprio segno (i gradi si leggono rispetto
    # a quello) e vicino al proprio pianeta. Dove ci stanno sono scritte dritte; in uno
    # spicchio affollato, o se la fascia e' stretta, sono scritte lungo il raggio, dove
    # occupano poco piu' di due gradi l'una.
    def band_labels() -> list[tuple[str, QPointF, float, QFont]]:
        mid, band = (R + r_zin) / 2, R - r_zin
        margin = lu * 0.15
        fm = QFontMetricsF(deg_font)
        # carattere delle scritte lungo il raggio: mai piu' lunghe della fascia
        fit = (band - 2 * margin - lu * 0.2) / max(1.0, fm.horizontalAdvance("29°59"))
        rad_font = QFont(deg_font)
        rad_font.setPixelSize(max(6, int(deg_font.pixelSize() * min(1.0, fit))))

        def box(c: QPointF, w: float, h: float, turn: float) -> QPolygonF:
            """Rettangolo w x h centrato in c, ruotato di `turn` gradi (antiorario)."""
            a = math.radians(turn)
            ux, uy = math.cos(a) * w / 2, -math.sin(a) * w / 2
            vx, vy = math.sin(a) * h / 2, math.cos(a) * h / 2
            return QPolygonF([QPointF(c.x() - ux - vx, c.y() - uy - vy),
                              QPointF(c.x() + ux - vx, c.y() + uy - vy),
                              QPointF(c.x() + ux + vx, c.y() + uy + vy),
                              QPointF(c.x() - ux + vx, c.y() - uy + vy)])

        def center_dist(a: QPointF, b: QPointF) -> float:
            """Distanza del centro della ruota dal segmento a-b."""
            dx, dy = b.x() - a.x(), b.y() - a.y()
            k = ((cx - a.x()) * dx + (cy - a.y()) * dy) / max(1e-9, dx * dx + dy * dy)
            k = min(1.0, max(0.0, k))
            return math.hypot(a.x() + k * dx - cx, a.y() + k * dy - cy)

        def free(poly: QPolygonF, sign: int, busy: list[QPolygonF]) -> bool:
            corners = [poly[i] for i in range(4)]
            for i, c in enumerate(corners):
                if center_dist(c, corners[(i + 1) % 4]) < r_zin + margin:
                    return False
                dx, dy = c.x() - cx, cy - c.y()
                if math.hypot(dx, dy) > R - margin:
                    return False
                lon = norm(math.degrees(math.atan2(dy, dx)) - 180.0 + chart.asc)
                if not 0.3 <= lon - sign * 30 <= 29.7:
                    return False
            return not any(poly.intersects(o) for o in busy)

        # il simbolo del segno e' un ostacolo: il suo disegno vero, non la casella
        sfont = sym(lu * 4.6)
        sfm = QFontMetricsF(sfont)
        glyphs, glyph_half = [], []
        for i in range(12):
            c = pt(i * 30 + 15, mid)
            br = sfm.tightBoundingRect(SIGN_GLYPHS[i])
            x = c.x() - sfm.horizontalAdvance(SIGN_GLYPHS[i]) / 2 + br.left()
            y = c.y() + (sfm.ascent() - sfm.descent()) / 2 + br.top()
            ink = QRectF(x, y, br.width(), br.height()).adjusted(-lu * 0.2, -lu * 0.2,
                                                                 lu * 0.2, lu * 0.2)
            glyphs.append(QPolygonF(ink))
            # quanti gradi occupa lungo la fascia, a destra e a sinistra del suo centro
            a = math.radians(180.0 + i * 30 + 15 - chart.asc)
            along = abs(ink.width() * math.sin(a)) + abs(ink.height() * math.cos(a))
            off = (ink.center().x() - c.x()) * math.sin(a) + (ink.center().y() - c.y()) * math.cos(a)
            glyph_half.append(math.degrees((along / 2 + abs(off)) / mid))

        row = deg_font.pixelSize() * 1.05
        upright = sorted((abs(k) * 0.25 + abs(r) * 0.15, k * 0.25, r * 0.25 * row)
                         for k in range(-24, 25) for r in range(-6, 7))

        def place_upright(group):
            """Scritte dritte, ognuna entro 6 gradi dal suo pianeta; None se non ci stanno."""
            busy, out = [glyphs[group[0][0]]], []
            for sign, lon, text in group:
                w, h = fm.horizontalAdvance(text) + lu * 0.2, deg_font.pixelSize() * 0.95
                for _cost, dlon, dr in upright:
                    c = pt(lon + dlon, mid + dr)
                    poly = box(c, w, h, 0.0)
                    if free(poly, sign, busy):
                        busy.append(poly)
                        out.append((text, c, 0.0, deg_font))
                        break
                else:
                    return None
            return out

        def place_radial(group):
            """Scritte lungo il raggio, nello stesso ordine dei pianeti, divise ai due
            lati del simbolo del segno e distanziate il minimo necessario."""
            sign = group[0][0]
            sep = math.degrees((rad_font.pixelSize() * 0.95 + lu * 0.15) / mid)
            lo, hi = sep / 2 + 0.3, 30.0 - sep / 2 - 0.3
            block = glyph_half[sign] + sep / 2
            xs = [lon - sign * 30 for _sg, lon, _t in group]
            best = None
            for k in range(len(xs) + 1):
                left = spread_between(xs[:k], lo, 15.0 - block, sep)
                right = spread_between(xs[k:], 15.0 + block, hi, sep)
                if left is None or right is None:
                    continue
                pos = left + right
                cost = sum(abs(a - b) for a, b in zip(pos, xs))
                if best is None or cost < best[0]:
                    best = (cost, pos)
            # spicchio strapieno: si rinuncia a schivare il simbolo, poi anche ai margini
            pos = best[1] if best else (spread_between(xs, lo, hi, sep) or xs)
            out = []
            for (_sg, _lon, text), x in zip(group, pos):
                turn = (180.0 + sign * 30 + x - chart.asc) % 360.0
                if 90.0 < turn < 270.0:           # mai capovolta
                    turn -= 180.0
                out.append((text, pt(sign * 30 + x, mid), turn, rad_font))
            return out

        result = []
        for sign in range(12):
            group = []
            for q in sorted(pts, key=lambda q: q.lon):
                sg, deg, mins = split_lon(q.lon)
                if sg == sign:
                    group.append((sign, sign * 30 + deg + mins / 60.0, f"{deg}°{mins:02d}"))
            if group:
                result.extend(place_upright(group) or place_radial(group))
        return result

    if opts.get("degrees", True):
        for text, c, turn, font in band_labels():
            if turn:
                p.save()
                p.translate(c)
                p.rotate(-turn)
                centered(text, QPointF(0.0, 0.0), fg, font)
                p.restore()
            else:
                centered(text, c, fg, font)
    # retrogradazione: una piccola R rossa a destra del simbolo, dalla parte del centro
    # (in alto nella meta' bassa della ruota, in basso in quella alta): cosi' non cade
    # sulle lineette dei pianeti interni ne' sui gradi di quelli in transito
    retro_col = QColor(t["hard"])
    retro_font = QFont(text_font)
    retro_font.setPixelSize(max(7, int(lu * 1.7)))
    retro_font.setBold(True)

    def retro_mark(c: QPointF, glyph: str, glyph_px: float) -> None:
        # attaccata al proprio simbolo, per non sembrare del pianeta vicino
        half = QFontMetricsF(sym(glyph_px)).tightBoundingRect(glyph).width() / 2
        dx = half + QFontMetricsF(retro_font).horizontalAdvance("R") / 2 + lu * 0.15
        dy = -0.36 if c.y() > cy else 0.36
        centered("R", QPointF(c.x() + dx, c.y() + glyph_px * dy), retro_col, retro_font)
    for q, s in zip(pts, shown):
        p.setPen(QPen(fg, lu * 0.2))
        p.drawLine(pt(q.lon, r_zin), pt(q.lon, r_zin - unit * 1.8))
        p.setPen(QPen(dim, lu * 0.12))
        p.drawLine(pt(q.lon, r_zin - unit * 1.8), pt(s, r_pl + lu * 2.6))
        p.drawLine(pt(q.lon, r_asp), pt(q.lon, r_asp + unit * 0.9))
        centered(q.glyph, pt(s, r_pl), fg, sym(lu * 4.4))
        if q.retrograde:
            retro_mark(pt(s, r_pl), q.glyph, lu * 4.4)

    # --- pianeti del tema esterno (transiti) ---------------------------------
    if outer is not None:
        opts_pts = [q for q in outer.points if not q.is_angle]
        oshown = spread_angles([q.lon for q in opts_pts], 6.5 * ls)
        for q, s in zip(opts_pts, oshown):
            p.setPen(QPen(transit_col, lu * 0.25))
            p.drawLine(pt(q.lon, R), pt(q.lon, R + unit * 1.4))
            p.setPen(QPen(transit_col, lu * 0.1))
            r_out = R + unit * 1.4       # fine della tacca; da qui in poi misure di scritta
            p.drawLine(pt(q.lon, r_out), pt(s, r_out + lu * 0.8))
            centered(q.glyph, pt(s, r_out + lu * 3.0), transit_col, sym(lu * 4.0))
            if q.retrograde:
                retro_mark(pt(s, r_out + lu * 3.0), q.glyph, lu * 4.0)
            centered(f"{int(q.lon % 30)}°", pt(s, r_out + lu * 6.6), transit_col, deg_font)

    # --- intestazione ------------------------------------------------------
    rect = full
    y = rect.top() + unit * 1.5
    for i, line in enumerate(lines):
        f = QFont(text_font)
        f.setBold(i == 0)
        f.setPixelSize(int(lu * (2.8 if i == 0 else 2.0)))
        p.setFont(f)
        p.setPen(fg if i == 0 else dim)
        p.drawText(QRectF(rect.left() + unit * 1.5, y, rect.width(), lu * 4),
                   Qt.AlignLeft | Qt.AlignTop, line)
        y += lu * (3.6 if i == 0 else 2.7)


class ChartWidget(QWidget):
    """La ruota a schermo. Si ingrandisce come una mappa: rotella del mouse (o due dita
    sul trackpad) nel punto in cui sta il puntatore, trascinamento per spostarsi,
    doppio clic o pulsante «Intero» per tornare al grafico completo."""
    ZOOM_MAX = 8.0
    ZOOM_STEP = 1.4

    def __init__(self, parent=None):
        super().__init__(parent)
        self.chart: Chart | None = None
        self.lines: list[str] = []
        self.outer: Chart | None = None
        self.cross: list | None = None
        self.outer_title = ""
        self.radix: Chart | None = None        # rivoluzioni: tema di nascita
        self.radix_cross: list | None = None   # aspetti rivoluzione x radix
        self.opts: dict = {}
        self.zoom = 1.0
        self.pan = QPointF(0.0, 0.0)     # angolo in alto a sinistra del disegno, in pixel
        self._drag: QPointF | None = None
        self.setMinimumSize(300, 300)
        self.zoom_buttons = []
        for text, tip, slot in (("+", "Ingrandisci il grafico (anche con la rotella del mouse)",
                                 self.zoom_in),
                                ("−", "Riduci il grafico", self.zoom_out),
                                ("Intero", "Torna al grafico intero (anche con un doppio clic)",
                                 self.zoom_reset)):
            b = QPushButton(text, self)
            b.setToolTip(tip)
            b.setAutoRepeat(text != "Intero")      # tenendo premuto continua
            b.setFocusPolicy(Qt.NoFocus)
            b.setCursor(Qt.ArrowCursor)
            b.clicked.connect(slot)
            b.installEventFilter(self)
            self.zoom_buttons.append(b)
        self._sync_zoom_ui()

    def sizeHint(self) -> QSize:
        return QSize(720, 720)

    def set_chart(self, chart: Chart | None, lines: list[str],
                  outer: Chart | None = None, cross: list | None = None) -> None:
        # un altro soggetto riparte dal grafico intero; lo stesso tema che cambia
        # (per esempio i transiti giorno per giorno) resta ingrandito dov'e'
        if chart is None or lines[:1] != self.lines[:1]:
            self.zoom, self.pan = 1.0, QPointF(0.0, 0.0)
        self.chart, self.lines, self.outer, self.cross = chart, lines, outer, cross
        self._sync_zoom_ui()
        self.update()

    # --- zoom ---------------------------------------------------------------
    def set_zoom(self, zoom: float, anchor: QPointF | None = None) -> None:
        """Porta l'ingrandimento a `zoom` tenendo fermo il punto `anchor` (il centro
        della finestra se manca)."""
        zoom = min(self.ZOOM_MAX, max(1.0, zoom))
        if self.chart is None:
            zoom = 1.0
        if anchor is None:
            anchor = QPointF(self.width() / 2, self.height() / 2)
        k = zoom / self.zoom
        self.pan = QPointF(anchor.x() - (anchor.x() - self.pan.x()) * k,
                           anchor.y() - (anchor.y() - self.pan.y()) * k)
        self.zoom = zoom
        self._clamp_pan()
        self._sync_zoom_ui()
        self.update()

    def zoom_in(self) -> None:
        self.set_zoom(self.zoom * self.ZOOM_STEP)

    def zoom_out(self) -> None:
        self.set_zoom(self.zoom / self.ZOOM_STEP)

    def zoom_reset(self) -> None:
        self.set_zoom(1.0)

    def _clamp_pan(self) -> None:
        # il disegno copre sempre tutta la finestra: non si puo' trascinarlo fuori
        w, h = self.width(), self.height()
        self.pan = QPointF(min(0.0, max(w - w * self.zoom, self.pan.x())),
                           min(0.0, max(h - h * self.zoom, self.pan.y())))

    def _sync_zoom_ui(self) -> None:
        zoomed = self.zoom > 1.001
        plus, minus, whole = self.zoom_buttons
        for b in self.zoom_buttons:
            b.setVisible(self.chart is not None)
        plus.setEnabled(self.zoom < self.ZOOM_MAX - 0.001)
        minus.setEnabled(zoomed)
        whole.setEnabled(zoomed)
        if self._drag is None:
            self.setCursor(Qt.OpenHandCursor if zoomed else Qt.ArrowCursor)

    def _place_zoom_buttons(self) -> None:
        plus, minus, whole = self.zoom_buttons
        big = QFont(self.font())
        big.setBold(True)
        big.setPointSizeF(self.font().pointSizeF() * 1.35)
        plus.setFont(big)
        minus.setFont(big)
        h = max(32, whole.sizeHint().height() + 4)
        whole.setFixedSize(max(whole.sizeHint().width() + 8, h * 2), h)
        plus.setFixedSize(h + 8, h)
        minus.setFixedSize(h + 8, h)
        x, y = self.width() - 8, self.height() - 8 - h
        for b in (whole, minus, plus):
            x -= b.width()
            b.move(x, y)
            x -= 6

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        old = event.oldSize()
        if old.width() > 0 and old.height() > 0:      # resta sullo stesso punto
            self.pan = QPointF(self.pan.x() * self.width() / old.width(),
                               self.pan.y() * self.height() / old.height())
        self._clamp_pan()
        self._place_zoom_buttons()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.StyleChange) and self.zoom_buttons:
            self._place_zoom_buttons()

    def eventFilter(self, obj, event) -> bool:
        # il programma reimposta il carattere di tutti i controlli quando cambia la
        # dimensione del testo: + e − tornano grandi e in grassetto
        if (event.type() == QEvent.FontChange and obj in self.zoom_buttons[:2]
                and not obj.font().bold()):
            self._place_zoom_buttons()
        return False

    def wheelEvent(self, event) -> None:
        if self.chart is None:
            return
        delta = event.angleDelta().y()
        if delta:
            # una tacca della rotella (120) = mezzo passo; il trackpad manda valori piccoli
            self.set_zoom(self.zoom * self.ZOOM_STEP ** (delta / 240.0), event.position())
        event.accept()

    def event(self, event) -> bool:
        # due dita che si allargano sul trackpad del Mac
        if (event.type() == QEvent.NativeGesture and self.chart is not None
                and event.gestureType() == Qt.ZoomNativeGesture):
            self.set_zoom(self.zoom * (1.0 + event.value()), event.position())
            return True
        return super().event(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.zoom > 1.001:
            self._drag = event.position() - self.pan
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:
        if self._drag is not None:
            self.pan = event.position() - self._drag
            self._clamp_pan()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._drag is not None:
            self._drag = None
            self._sync_zoom_ui()

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() != Qt.LeftButton or self.chart is None:
            return
        if self.zoom > 1.001:
            self.zoom_reset()
        else:
            self.set_zoom(2.5, event.position())

    def theme(self) -> str:
        from . import themes
        if themes.current is not None:          # tema grafico aggiuntivo: colori suoi
            THEMES["_tema"] = themes.current["chart"]
            return "_tema"
        return "dark" if self.palette().window().color().lightness() < 128 else "light"

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        rect, opts = QRectF(self.rect()), self.opts
        if self.zoom > 1.001:
            # il disegno e' piu' grande della finestra e le scritte crescono meno della
            # ruota (radice dell'ingrandimento): cosi' i pianeti vicini si separano
            rect = QRectF(self.pan.x(), self.pan.y(), rect.width() * self.zoom,
                          rect.height() * self.zoom)
            opts = dict(opts, label_scale=self.zoom ** -0.5)
        draw_chart(p, rect, self.chart, self.lines, self.theme(), self.outer, self.cross,
                   opts=opts, radix=self.radix)
        p.end()

    def export_pdf(self, path: str) -> None:
        from . import sheet
        sheet.export_pdf(path, self.chart, self.lines, self.outer, self.cross,
                         self.outer_title, opts=self.opts, radix=self.radix,
                         radix_cross=self.radix_cross)

    def export_png(self, path: str) -> None:
        from . import sheet
        sheet.export_png(path, self.chart, self.lines, self.outer, self.cross,
                         self.outer_title, opts=self.opts, radix=self.radix,
                         radix_cross=self.radix_cross)

    def _old_export_pdf(self, path: str) -> None:
        w = QPdfWriter(path)
        w.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait,
                                    QMarginsF(12, 12, 12, 12)))
        w.setResolution(300)
        p = QPainter(w)
        width = w.width()
        draw_chart(p, QRectF(0, 0, width, width * 1.13), self.chart, self.lines, "light",
                   self.outer, self.cross)
        p.end()

    def _old_export_png(self, path: str, size: int = 2000) -> None:
        from PySide6.QtGui import QImage
        img = QImage(size, int(size * 1.13), QImage.Format_ARGB32)
        p = QPainter(img)
        draw_chart(p, QRectF(0, 0, size, size * 1.13), self.chart, self.lines, "light",
                   self.outer, self.cross)
        p.end()
        img.save(path)
