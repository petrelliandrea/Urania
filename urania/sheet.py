"""Foglio di esportazione orizzontale: nome e dati in alto a sinistra,
longitudini planetarie, griglia "aspetti & orbite" e ruota del tema."""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPageLayout, QPageSize,
                           QPainter, QPdfWriter, QPen)

from .astro import (ASPECT_GLYPHS, ASPECT_POINT_KEYS, ASTEROID_KEYS, SIGN_GLYPHS, Chart,
                    split_lon)
from .chart_widget import SYMBOL_FONTS, THEMES, draw_chart, load_symbol_font
from .logo import draw_logo

BLUE = "#1f4fa3"
ASPECT_COLORS = {"cong": "#2e7d32", "opp": "#d0342c", "quad": "#d0342c",
                 "trig": "#1f6fd6", "sest": "#1f6fd6"}


def _font(px: float, bold: bool = False, symbols: bool = False) -> QFont:
    f = QFont()
    if symbols:
        f.setFamilies(SYMBOL_FONTS)
    f.setPixelSize(max(6, int(px)))
    f.setBold(bold)
    return f


def _positions(p: QPainter, x: float, y: float, width: float, k: float, title: str,
               points: list, color: QColor) -> float:
    """Elenco su due colonne: simbolo, gradi e primi, R, segno. Ritorna la y finale."""
    t = THEMES["light"]
    p.setFont(_font(2.3 * k, True))
    p.setPen(QColor(BLUE))
    p.drawText(QRectF(x, y, width, 3.2 * k), Qt.AlignLeft | Qt.AlignVCenter, title)
    y += 4.0 * k
    rows = (len(points) + 1) // 2
    row_h, col_w = 3.1 * k, width / 2
    for i, q in enumerate(points):
        cx, cy = x + (i // rows) * col_w, y + (i % rows) * row_h
        p.setFont(_font(2.6 * k, symbols=True))
        p.setPen(color)
        p.drawText(QRectF(cx, cy, 4.5 * k, row_h), Qt.AlignCenter, q.glyph)
        sign, deg, mins = split_lon(q.lon)
        p.setFont(_font(2.0 * k))
        p.drawText(QRectF(cx + 5 * k, cy, 9 * k, row_h), Qt.AlignLeft | Qt.AlignVCenter,
                   f"{deg:02d}°{mins:02d}'")
        if q.retrograde:                       # piccola e rossa, staccata dai gradi
            p.setFont(_font(1.6 * k, True))
            p.setPen(QColor(t["hard"]))
            p.drawText(QRectF(cx + 11.8 * k, cy, 3 * k, row_h),
                       Qt.AlignLeft | Qt.AlignVCenter, "R")
        p.setFont(_font(2.7 * k, symbols=True))
        p.setPen(QColor(t["elements"][sign % 4]))
        p.drawText(QRectF(cx + 13.6 * k, cy, 4.5 * k, row_h), Qt.AlignCenter, SIGN_GLYPHS[sign])
    return y + rows * row_h


def _grid(p: QPainter, x: float, y: float, width: float, k: float, chart: Chart) -> float:
    """Griglia triangolare: simbolo dell'aspetto e orbita (gradi interi)."""
    keys = ASPECT_POINT_KEYS[:12] + ASTEROID_KEYS + ASPECT_POINT_KEYS[12:]
    pts = [q for key in keys for q in chart.points if q.key == key]
    cols = [q for q in pts if not q.is_angle]          # AS e MC solo come righe
    found = {}
    for a in chart.aspects:
        found[(a.p1.key, a.p2.key)] = found[(a.p2.key, a.p1.key)] = a
    p.setFont(_font(2.3 * k, True))
    p.setPen(QColor(BLUE))
    p.drawText(QRectF(x, y, width, 3.2 * k), Qt.AlignLeft | Qt.AlignVCenter,
               "ASPETTI & ORBITE")
    y += 4.2 * k
    label_w = 5.0 * k
    cw = min(4.6 * k, (width - label_w) / len(cols))
    ch = min(2.9 * k, cw * 0.7)
    ink = QColor("#1c1c1e")
    for i, row in enumerate(pts[1:], start=1):
        ry = y + (i - 1) * ch
        p.setFont(_font(min(2.4 * k, ch * 0.85), symbols=True))
        p.setPen(ink)
        p.drawText(QRectF(x, ry, label_w, ch), Qt.AlignCenter, row.glyph)
        for j in range(min(i, len(cols))):
            cell = QRectF(x + label_w + j * cw, ry, cw, ch)
            p.setPen(QPen(QColor("#6b6b70"), max(0.5, 0.1 * k)))
            p.drawRect(cell)
            a = found.get((row.key, cols[j].key))
            if a:
                p.setPen(QColor(ASPECT_COLORS.get(a.key, "#6b6b70")))
                text = f"{ASPECT_GLYPHS[a.key]}{int(a.orb + 0.5):02d}"
                p.setFont(_font(ch * (0.62 if len(text) <= 3 else 0.5), symbols=True))
                p.drawText(cell, Qt.AlignCenter, text)
    by = y + (len(pts) - 1) * ch
    p.setFont(_font(min(2.4 * k, cw * 0.6), symbols=True))
    p.setPen(ink)
    for j, q in enumerate(cols):
        p.drawText(QRectF(x + label_w + j * cw, by, cw, ch * 1.2), Qt.AlignCenter, q.glyph)
    return by + ch * 1.2


def _cross_grid(p: QPainter, x: float, y: float, width: float, k: float, chart: Chart,
                radix: Chart, cross: list) -> float:
    """Tabella delle rivoluzioni, come nell'originale: una riga per ogni pianeta della
    rivoluzione (con AS e MC), una colonna per ogni pianeta del tema di nascita."""
    keys = ASPECT_POINT_KEYS[:12] + ASTEROID_KEYS + ASPECT_POINT_KEYS[12:]
    rows = [q for key in keys for q in chart.points if q.key == key]
    cols = [q for key in keys for q in radix.points if q.key == key and not q.is_angle]
    found = {(a.p1.key, a.p2.key): a for a in cross}
    ink, dim = QColor("#1c1c1e"), QColor("#55555a")
    p.setFont(_font(2.3 * k, True))
    p.setPen(QColor(BLUE))
    p.drawText(QRectF(x, y, width, 3.2 * k), Qt.AlignLeft | Qt.AlignVCenter,
               "ASPETTI & ORBITE")
    y += 3.6 * k
    label_w = 5.0 * k
    cw = min(4.6 * k, (width - label_w) / len(cols))
    ch = min(2.9 * k, cw * 0.7)
    p.setFont(_font(1.5 * k))
    p.setPen(dim)
    p.drawText(QRectF(x, y, width, 2.4 * k), Qt.AlignLeft | Qt.AlignVCenter,
               "\u2193 PIANETI RIVOLUZIONE")
    y += 2.6 * k
    for i, row in enumerate(rows):
        ry = y + i * ch
        p.setFont(_font(min(2.4 * k, ch * 0.85), symbols=True))
        p.setPen(ink)
        p.drawText(QRectF(x, ry, label_w, ch), Qt.AlignCenter, row.glyph)
        for j, col in enumerate(cols):
            cell = QRectF(x + label_w + j * cw, ry, cw, ch)
            p.setPen(QPen(QColor("#6b6b70"), max(0.5, 0.1 * k)))
            p.drawRect(cell)
            a = found.get((row.key, col.key))
            if a:
                p.setPen(QColor(ASPECT_COLORS.get(a.key, "#6b6b70")))
                text = f"{ASPECT_GLYPHS[a.key]}{int(a.orb + 0.5):02d}"
                p.setFont(_font(ch * (0.62 if len(text) <= 3 else 0.5), symbols=True))
                p.drawText(cell, Qt.AlignCenter, text)
    by = y + len(rows) * ch
    p.setFont(_font(min(2.4 * k, cw * 0.6), symbols=True))
    p.setPen(ink)
    for j, q in enumerate(cols):
        p.drawText(QRectF(x + label_w + j * cw, by, cw, ch * 1.2), Qt.AlignCenter, q.glyph)
    by += ch * 1.2
    p.setFont(_font(1.5 * k))
    p.setPen(dim)
    p.drawText(QRectF(x + label_w, by, len(cols) * cw, 2.4 * k), Qt.AlignCenter,
               "PIANETI RADIX")
    return by + 2.4 * k


def draw_sheet(p: QPainter, rect: QRectF, chart: Chart, lines: list[str],
               outer: Chart | None = None, cross: list | None = None,
               outer_title: str = "", opts: dict | None = None,
               radix: Chart | None = None, radix_cross: list | None = None) -> None:
    if outer is not None:
        radix = None
    load_symbol_font()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.fillRect(rect, QColor("#ffffff"))
    u = rect.height() / 100.0
    m = 4.0 * u
    ink, dim = QColor("#1c1c1e"), QColor("#55555a")

    # ruota a destra, quadrata, alta quanto il foglio
    side = rect.height() - 2 * m
    wheel = QRectF(rect.right() - side - 0.5 * u, rect.top() + m, side, side)
    # il cerchio e' piu' piccolo del suo riquadro: la colonna sinistra puo' sconfinarvi
    left_w = wheel.left() - rect.left() - m + 7 * u
    draw_chart(p, wheel, chart, [], "light", outer, cross, cusp_labels=True, opts=opts,
               radix=radix)

    # intestazione: nome e dettagli in alto a sinistra
    x, y = rect.left() + m, rect.top() + m
    p.setPen(ink)
    name = lines[0] if lines else ""
    name_w, size = left_w + 14 * u, 3.4 * u
    while size > 1.6 * u and QFontMetricsF(_font(size, True)).horizontalAdvance(name) > name_w:
        size -= 0.1 * u
    p.setFont(_font(size, True))
    p.drawText(QRectF(x, y, name_w, 5 * u), Qt.AlignLeft | Qt.AlignVCenter, name)
    y += 5.6 * u
    p.setFont(_font(1.9 * u))
    p.setPen(dim)
    for line in lines[1:]:
        p.drawText(QRectF(x, y, left_w + 4 * u, 2.8 * u), Qt.AlignLeft | Qt.AlignVCenter, line)
        y += 2.8 * u
    y += 2.5 * u

    # colonna sinistra: si rimpicciolisce se il contenuto non ci sta
    natal = [q for q in chart.points if not q.is_angle]
    transit = [q for q in outer.points if not q.is_angle] if outer else []
    n_grid = len([q for q in chart.points if q.key in ASPECT_POINT_KEYS + ASTEROID_KEYS])
    need = (4.0 + (len(natal) + 1) // 2 * 3.1 + 2.5
            + ((4.0 + (len(transit) + 1) // 2 * 3.1 + 2.5) if transit else 0)
            + 4.2 + n_grid * 2.9 + 2.0 + (10.0 if radix is not None else 0.0)) * u
    avail = rect.bottom() - m - y
    k = u * min(1.0, avail / need)
    drop = 0.0
    if radix is not None:
        # la tabella piena arriva fin sotto la scritta AS della ruota: la prima riga parte
        # un po' piu' in basso, e se serve la colonna si stringe quel tanto che basta
        clear = wheel.center().y() + 2.4 * u
        above = 4.0 + (len(natal) + 1) // 2 * 3.1 + 2.5 + 6.2      # fino alla prima riga
        for _ in range(60):
            drop = max(0.0, clear - (y + above * k))
            if need / u * k + drop <= avail:
                break
            k *= 0.99
    width = min(left_w, 62 * u)
    y = _positions(p, x, y, min(width, 44 * k), k, "LONGITUDINI PLANETARIE"
                   + (" RIVOLUZIONE" if radix is not None else ""), natal, ink) + 2.5 * k
    if transit:
        y = _positions(p, x, y, min(width, 44 * k), k,
                       (outer_title or "TRANSITI").upper(), transit,
                       QColor("#b45309")) + 2.5 * k
    if radix is not None:
        y = _cross_grid(p, x, y + drop, width, k, chart, radix, radix_cross or [])
        p.setFont(_font(1.7 * k, True))
        p.setPen(QColor(BLUE))
        p.drawText(QRectF(x, y + 1.2 * k, width, 2.6 * k), Qt.AlignLeft | Qt.AlignVCenter,
                   "DOMIFICAZIONE RADIX SUL CERCHIO INTERNO")
    else:
        _grid(p, x, y, width, k, chart)

    # in basso a destra: logo, nome del programma e data di stampa
    size = 6.0 * u
    lx, ly = rect.right() - m - size, rect.bottom() - m - size - 3.0 * u
    draw_logo(p, QRectF(lx, ly, size, size), flat=True)
    p.setPen(ink)
    p.setFont(_font(2.2 * u, True))
    p.drawText(QRectF(lx - 16 * u, ly, 15 * u, size), Qt.AlignRight | Qt.AlignVCenter, "Urania")
    p.setFont(_font(1.7 * u))
    p.setPen(dim)
    p.drawText(QRectF(lx - 16 * u, ly + size, 16 * u + size, 3 * u),
               Qt.AlignRight | Qt.AlignVCenter, dt.date.today().strftime("%d/%m/%Y"))


def export_pdf(path: str, chart: Chart, lines: list[str], outer=None, cross=None,
               outer_title: str = "", opts: dict | None = None, radix=None,
               radix_cross=None) -> None:
    w = QPdfWriter(path)
    w.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Landscape,
                                QMarginsF(6, 6, 6, 6)))
    w.setResolution(300)
    p = QPainter(w)
    draw_sheet(p, QRectF(0, 0, w.width(), w.height()), chart, lines, outer, cross, outer_title,
               opts, radix, radix_cross)
    p.end()


def export_png(path: str, chart: Chart, lines: list[str], outer=None, cross=None,
               outer_title: str = "", height: int = 2100, opts: dict | None = None,
               radix=None, radix_cross=None) -> None:
    img = QImage(int(height * 1.4142), height, QImage.Format_ARGB32)
    p = QPainter(img)
    draw_sheet(p, QRectF(0, 0, img.width(), img.height()), chart, lines, outer, cross,
               outer_title, opts, radix, radix_cross)
    p.end()
    img.save(path)
