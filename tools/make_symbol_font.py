"""Genera urania/data/UraniaSimboli.ttf: i due simboli che i caratteri di sistema
non hanno, ridisegnati dalla stampa dell'originale.

  U+F0A50  quintile     stella a cinque punte
  U+F0A51  biquintile   la stessa stella con un piccolo 2 in alto a sinistra

Serve solo a chi sviluppa:  pip install fonttools  e poi
  python tools/make_symbol_font.py
"""
from __future__ import annotations

import math
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainterPath, QPainterPathStroker

OUT = Path(__file__).resolve().parent.parent / "urania" / "data" / "UraniaSimboli.ttf"
FAMILY = "Urania Simboli"
QUINTILE, BIQUINTILE = 0xF0A50, 0xF0A51

UPM, ASCENT, DESCENT = 1000, 800, 200
R, CY, STROKE = 324, 321, 72           # stella: raggio, centro, spessore
ARMS = (90, 28, 152, 235, 305)         # gradi, come nella stampa


def stroke(points: list[tuple[float, float]], width: float) -> QPainterPath:
    path = QPainterPath(QPointF(*points[0]))
    for pt in points[1:]:
        path.lineTo(QPointF(*pt))
    s = QPainterPathStroker()
    s.setWidth(width)
    s.setCapStyle(Qt.RoundCap)
    s.setJoinStyle(Qt.RoundJoin)
    return s.createStroke(path)


def star(cx: float) -> QPainterPath:
    out = QPainterPath()
    out.setFillRule(Qt.WindingFill)
    for a in ARMS:
        r = math.radians(a)
        out = out.united(stroke([(cx, CY), (cx + R * math.cos(r), CY + R * math.sin(r))],
                                STROKE))
    return out


def two(x: float, y: float, w: float, h: float) -> QPainterPath:
    """Un 2 nel riquadro (x, y, w, h), y = linea di base."""
    r = w / 2
    cx, cy = x + r, y + h - r
    pts = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
           for a in (165, 135, 105, 75, 45, 15, -15, -40)]
    pts += [(x, y), (x + w, y)]
    return stroke(pts, 54)


def glyph(path: QPainterPath):
    pen = TTGlyphPen(None)
    for poly in path.simplified().toSubpathPolygons():
        pts = [(round(p.x()), round(p.y())) for p in poly]
        if pts[0] == pts[-1]:
            pts.pop()
        clean = [p for i, p in enumerate(pts) if p != pts[i - 1]]
        if len(clean) < 3:
            continue
        pen.moveTo(clean[0])
        for p in clean[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph()


def main() -> None:
    quint = star(360)
    biq = star(512).united(two(44, 555, 140, 180))
    empty = TTGlyphPen(None).glyph()
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder([".notdef", "quintile", "biquintile"])
    fb.setupCharacterMap({QUINTILE: "quintile", BIQUINTILE: "biquintile"})
    fb.setupGlyf({".notdef": empty, "quintile": glyph(quint), "biquintile": glyph(biq)})
    fb.setupHorizontalMetrics({".notdef": (500, 0), "quintile": (720, 39),
                               "biquintile": (875, 17)})
    fb.setupHorizontalHeader(ascent=ASCENT, descent=-DESCENT)
    fb.setupNameTable({"familyName": FAMILY, "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=ASCENT, sTypoDescender=-DESCENT, usWinAscent=ASCENT,
                usWinDescent=DESCENT)
    fb.setupPost()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fb.save(str(OUT))
    print("scritto", OUT, OUT.stat().st_size, "byte")


if __name__ == "__main__":
    main()
