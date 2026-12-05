"""Logo e schermata di avvio di Urania, disegnati in vettoriale."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QRadialGradient)

from . import __version__

GOLD = "#f2c14e"
NIGHT_TOP, NIGHT_BOTTOM = "#1a1f4d", "#3b2a7a"


def _star(c: QPointF, r_long: float, r_short: float, r_inner: float) -> QPainterPath:
    """Stella a otto punte: quattro raggi lunghi e quattro corti."""
    path = QPainterPath()
    for i in range(16):
        a = math.radians(i * 22.5 - 90)
        r = r_inner if i % 2 else (r_long if i % 4 == 0 else r_short)
        pt = QPointF(c.x() + r * math.cos(a), c.y() + r * math.sin(a))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    return path


def draw_logo(p: QPainter, rect: QRectF, background: bool = True,
              flat: bool = False) -> None:
    """Una stella dentro l'anello dello zodiaco, su cielo notturno.
    `flat`: solo tinte piene, senza sfumature ne' trasparenze. Serve per il PDF
    e la stampa, dove le sfumature trasparenti diventano una macchia opaca."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    side = min(rect.width(), rect.height())
    u = side / 100.0
    c = rect.center()
    box = QRectF(c.x() - side / 2, c.y() - side / 2, side, side)
    if background:
        g = QLinearGradient(box.topLeft(), box.bottomRight())
        g.setColorAt(0, QColor(NIGHT_TOP))
        g.setColorAt(1, QColor(NIGHT_BOTTOM))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2a2563") if flat else g)
        p.drawRoundedRect(box, 22 * u, 22 * u)
    gold = QColor(GOLD)
    # anello zodiacale con dodici tacche
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(gold, 2.6 * u))
    p.drawEllipse(c, 36 * u, 36 * u)
    p.setPen(QPen(gold, 1.1 * u))
    p.drawEllipse(c, 29 * u, 29 * u)
    for i in range(12):
        a = math.radians(i * 30)
        p.drawLine(QPointF(c.x() + 29 * u * math.cos(a), c.y() + 29 * u * math.sin(a)),
                   QPointF(c.x() + 36 * u * math.cos(a), c.y() + 36 * u * math.sin(a)))
    # stella centrale con alone
    halo = QRadialGradient(c, 24 * u)
    halo.setColorAt(0, QColor(255, 244, 200, 110))
    halo.setColorAt(1, QColor(255, 244, 200, 0))
    p.setPen(Qt.NoPen)
    if not flat:
        p.setBrush(halo)
        p.drawEllipse(c, 24 * u, 24 * u)
    p.setBrush(QColor("#fff6d8"))
    p.drawPath(_star(c, 23 * u, 11 * u, 4.2 * u))
    # tre piccole stelle
    p.setBrush(gold)
    for dx, dy, r in ((-27, -30, 1.8), (31, -24, 1.3), (27, 31, 1.6)):
        p.drawEllipse(QPointF(c.x() + dx * u, c.y() + dy * u), r * u, r * u)
    p.restore()


def logo_pixmap(size: int = 256) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    draw_logo(p, QRectF(0, 0, size, size))
    p.end()
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for s in (16, 32, 48, 64, 128, 256, 512):
        icon.addPixmap(logo_pixmap(s))
    return icon


def splash_pixmap(width: int = 640, height: int = 380) -> QPixmap:
    pm = QPixmap(width, height)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    g = QLinearGradient(0, 0, width, height)
    g.setColorAt(0, QColor(NIGHT_TOP))
    g.setColorAt(1, QColor(NIGHT_BOTTOM))
    p.fillRect(0, 0, width, height, g)
    # cielo stellato discreto, sempre uguale
    p.setPen(Qt.NoPen)
    seed = 7
    for _ in range(70):
        seed = (seed * 1103515245 + 12345) % 2147483648
        x = seed % width
        seed = (seed * 1103515245 + 12345) % 2147483648
        y = seed % height
        r = 0.6 + (seed >> 8) % 10 / 10
        p.setBrush(QColor(255, 255, 255, 60 + (seed >> 4) % 90))
        p.drawEllipse(QPointF(x, y), r, r)
    draw_logo(p, QRectF(40, height / 2 - 120, 220, 220), background=False)
    f = QFont()
    f.setPixelSize(72)
    f.setWeight(QFont.DemiBold)
    f.setLetterSpacing(QFont.AbsoluteSpacing, 2)
    p.setFont(f)
    p.setPen(QColor("#fff6d8"))
    p.drawText(QRectF(290, height / 2 - 95, width - 300, 90), Qt.AlignLeft | Qt.AlignVCenter,
               "Urania")
    f2 = QFont()
    f2.setPixelSize(20)
    p.setFont(f2)
    p.setPen(QColor(GOLD))
    p.drawText(QRectF(294, height / 2, width - 300, 30), Qt.AlignLeft | Qt.AlignVCenter,
               "Astrologia")
    f3 = QFont()
    f3.setPixelSize(13)
    p.setFont(f3)
    p.setPen(QColor(255, 255, 255, 170))
    p.drawText(QRectF(294, height / 2 + 34, width - 300, 24), Qt.AlignLeft | Qt.AlignVCenter,
               f"versione {__version__}")
    p.end()
    return pm
