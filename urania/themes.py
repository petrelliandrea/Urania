"""Temi grafici aggiuntivi (oltre a chiaro, scuro e "come il sistema").

Ogni tema e' una tavolozza di colori piu' poche regole di forma. Viene applicato
con lo stile "Fusion" di Qt, che ha lo stesso aspetto su Windows e su macOS.
I fogli esportati e stampati non dipendono dal tema.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

BUILTIN = [("system", "Come il sistema"), ("light", "Chiaro"), ("dark", "Scuro")]

THEMES: dict[str, dict] = {
    "carta": dict(
        name="Cartoncino", dark=False, family=None, scale=1.0,
        bg="#efe4cf", card="#fbf6ea", field="#fffdf6", ink="#3b2f24", edge="#8a6f4d", edge_w=2,
        shade="#cdb892", lift=4, muted="#7c6a55", radius=12, double=False,
        select="#f6dfa8", zebra="#f3e8d0", accent="#2f7f79", on_accent="#fffaf0", tab_off="#e6d6b6",
        buttons=["#c0553a", "#2f7f79", "#d9a441", "#7c6a55"],
        button_text=["#fffaf0", "#fffaf0", "#3b2f24", "#fffaf0"],
        chart=dict(bg="#fbf6ea", fg="#3b2f24", dim="#8a7a66", ring="#f1e3c4",
                   elements=["#c0553a", "#5d7f3a", "#c98a1b", "#2f6f9a"],
                   hard="#c0553a", soft="#2f7f79", conj="#5d7f3a", minor="#b9aa92")),
    "notte": dict(
        name="Notte stellata", dark=True, family=None, scale=1.0,
        bg="#141a3c", card="#1e2552", field="#161c44", ink="#f3ead2", edge="#c9a23f", edge_w=1,
        shade=None, lift=0, muted="#9aa3cf", radius=10, double=False,
        select="#3a3f86", zebra="#232b5e", accent="#f2c14e", on_accent="#1a1f4d", tab_off="#171d45",
        buttons=["#f2c14e", "#2c3570", "#2c3570", "#2c3570"],
        button_text=["#1a1f4d", "#f3ead2", "#f3ead2", "#f3ead2"],
        chart=dict(bg="#1e2552", fg="#f3ead2", dim="#8f98c7", ring="#2a3270",
                   elements=["#ff8a70", "#8fd694", "#f2c14e", "#7fc4ff"],
                   hard="#ff7a66", soft="#7fc4ff", conj="#8fd694", minor="#6d76a8")),
    "pergamena": dict(
        name="Pergamena", dark=False, family="Georgia", scale=1.0,
        bg="#e9dcc0", card="#f4ead3", field="#faf3e2", ink="#3a2a1a", edge="#6b4f2e", edge_w=1,
        shade=None, lift=0, muted="#7a6347", radius=3, double=True,
        select="#e2cf9f", zebra="#ede0c4", accent="#7b2d26", on_accent="#f7efdc", tab_off="#e2d3b3",
        buttons=["#7b2d26", "#f4ead3", "#f4ead3", "#f4ead3"],
        button_text=["#f7efdc", "#3a2a1a", "#3a2a1a", "#3a2a1a"],
        chart=dict(bg="#f4ead3", fg="#3a2a1a", dim="#8a7355", ring="#e6d6b0",
                   elements=["#8f2f25", "#4f6b2c", "#8a6412", "#2b556f"],
                   hard="#8f2f25", soft="#2b556f", conj="#4f6b2c", minor="#b3a183")),
    "pastello": dict(
        name="Pastello", dark=False, family=None, scale=1.0,
        bg="#eef1f6", card="#ffffff", field="#f3f5f9", ink="#27303f", edge="#d5dbe6", edge_w=0,
        shade="#dde2ea", lift=3, muted="#7b8798", radius=14, double=False,
        select="#e6ebff", zebra="#f6f8fb", accent="#6c8cff", on_accent="#ffffff", tab_off="#e4e8f0",
        buttons=["#6c8cff", "#e6ebff", "#e6ebff", "#eef1f6"],
        button_text=["#ffffff", "#3d55c9", "#3d55c9", "#55607a"],
        chart=dict(bg="#ffffff", fg="#27303f", dim="#9aa4b4", ring="#f0f3f9",
                   elements=["#f0766b", "#58b98a", "#e7a93a", "#5a9be6"],
                   hard="#f0766b", soft="#5a9be6", conj="#58b98a", minor="#c3cad6")),
    "nitido": dict(
        name="Grande e nitido", dark=False, family=None, scale=1.2,
        bg="#ffffff", card="#ffffff", field="#ffffff", ink="#000000", edge="#000000", edge_w=2,
        shade=None, lift=0, muted="#333333", radius=5, double=False,
        select="#ffe45c", zebra="#f0f0f0", accent="#003d99", on_accent="#ffffff", tab_off="#e6e6e6",
        buttons=["#003d99", "#ffffff", "#ffffff", "#ffffff"],
        button_text=["#ffffff", "#000000", "#000000", "#000000"],
        chart=dict(bg="#ffffff", fg="#000000", dim="#4a4a4a", ring="#ececec",
                   elements=["#b00020", "#1b6b1b", "#8a5a00", "#003d99"],
                   hard="#b00020", soft="#003d99", conj="#1b6b1b", minor="#8a8a8a")),
}

MENU = BUILTIN + [(key, t["name"]) for key, t in THEMES.items()]

# tema in uso: None per quelli di sistema, altrimenti il dizionario del tema
current: dict | None = None


def palette(t: dict) -> QPalette:
    p = QPalette()
    c = lambda k: QColor(t[k])
    for role, key in ((QPalette.Window, "bg"), (QPalette.WindowText, "ink"), (QPalette.Base, "card"),
                      (QPalette.AlternateBase, "zebra"), (QPalette.Text, "ink"),
                      (QPalette.Button, "field"), (QPalette.ButtonText, "ink"),
                      (QPalette.Highlight, "accent"), (QPalette.HighlightedText, "on_accent"),
                      (QPalette.ToolTipBase, "card"), (QPalette.ToolTipText, "ink"),
                      (QPalette.PlaceholderText, "muted"), (QPalette.Link, "accent"),
                      (QPalette.Light, "card"), (QPalette.Midlight, "zebra"),
                      (QPalette.Mid, "edge"), (QPalette.Dark, "edge"), (QPalette.Shadow, "edge")):
        p.setColor(role, c(key))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, c("muted"))
    return p


def _assets(t: dict) -> dict:
    """Disegna freccine e segno di spunta nei colori del tema e ne ritorna i percorsi.
    Servono al foglio di stile: senza immagini proprie le caselle numeriche e a
    discesa perdono le frecce."""
    import tempfile
    from pathlib import Path
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QImage, QPainter, QPen, QPolygonF
    folder = Path(tempfile.gettempdir()) / "urania_temi"
    folder.mkdir(exist_ok=True)
    tag = t["name"].lower().replace(" ", "_")
    out = {}

    def make(name, w, h, draw):
        img = QImage(w * 2, h * 2, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.scale(2, 2)
        draw(p)
        p.end()
        path = folder / f"{tag}_{name}.png"
        img.save(str(path))
        out[name] = path.as_posix()

    def triangle(up: bool):
        def draw(p):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["ink"]))
            pts = [QPointF(1, 5), QPointF(9, 5), QPointF(5, 1)] if up else \
                  [QPointF(1, 1), QPointF(9, 1), QPointF(5, 5)]
            p.drawPolygon(QPolygonF(pts))
        return draw

    def check(p):
        pen = QPen(QColor(t["on_accent"]), 2.2)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPolyline(QPolygonF([QPointF(3, 7.5), QPointF(6, 10.5), QPointF(11.5, 4)]))

    def dot(p):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["on_accent"]))
        p.drawEllipse(QPointF(7, 7), 3, 3)
    make("su", 10, 6, triangle(True))
    make("giu", 10, 6, triangle(False))
    make("spunta", 14, 14, check)
    make("punto", 14, 14, dot)
    return out


def stylesheet(t: dict) -> str:
    """Poche regole di forma; i colori sono scritti per esteso, cosi' valgono
    anche per le finestre nascoste nel momento in cui il tema cambia."""
    v = dict(t)
    v["bw"] = max(1, t["edge_w"])
    v["r"] = t["radius"]
    v["rs"] = min(t["radius"], 8)
    for i in range(4):
        v[f"b{i}"], v[f"t{i}"] = t["buttons"][i], t["button_text"][i]
    # caselle di spunta e pallini: contorno ben visibile su qualsiasi sfondo
    v["ind"] = t["edge"] if t["edge_w"] else t["muted"]
    v["ibw"] = max(2, t["edge_w"])
    v.update(_assets(t))
    return """
QToolTip {{ color: {ink}; background: {card}; border: 1px solid {edge}; }}
QMenuBar {{ background: {bg}; color: {ink}; }}
QMenuBar::item {{ background: transparent; padding: 4px 10px; }}
QMenuBar::item:selected {{ background: {select}; color: {ink}; }}
QMenu {{ background: {card}; color: {ink}; border: 1px solid {edge}; }}
QMenu::item {{ padding: 5px 26px 5px 22px; }}
QMenu::item:selected {{ background: {select}; color: {ink}; }}
QMenu::separator {{ height: 1px; background: {edge}; margin: 4px 8px; }}
QPushButton {{ background: {field}; color: {ink}; border: {bw}px solid {edge};
               border-radius: {rs}px; padding: 5px 14px; }}
QPushButton:hover {{ background: {select}; }}
QPushButton:checked {{ background: {accent}; color: {on_accent}; }}
QPushButton:disabled {{ color: {muted}; background: {zebra}; }}
QLineEdit, QPlainTextEdit {{ background: {field}; color: {ink}; border: {bw}px solid {edge};
               border-radius: {rs}px; padding: 3px 6px;
               selection-background-color: {accent}; selection-color: {on_accent}; }}
QListWidget, QTableWidget {{ background: {card}; alternate-background-color: {zebra};
               color: {ink}; border: none; gridline-color: {zebra}; }}
QListWidget::item {{ padding: 4px 6px; border-radius: {rs}px; }}
QListWidget::item:selected, QTableWidget::item:selected {{ background: {select}; color: {ink}; }}
QHeaderView::section {{ background: {card}; color: {muted}; border: none;
               border-bottom: 1px solid {edge}; padding: 4px 6px; font-weight: bold; }}
QTableCornerButton::section {{ background: {card}; border: none; }}
QTabBar::tab {{ background: {tab_off}; color: {muted}; border: {bw}px solid {edge};
               border-bottom: none; border-top-left-radius: {rs}px;
               border-top-right-radius: {rs}px; padding: 5px 12px; margin-right: 3px; }}
QTabBar::tab:selected {{ background: {card}; color: {ink}; font-weight: bold; }}
QTabWidget::pane {{ border: {bw}px solid {edge}; border-radius: {rs}px; }}
QToolButton {{ color: {ink}; border-radius: {rs}px; padding: 3px 8px; border: none; }}
QToolButton:hover {{ background: {select}; }}
QToolButton[azione="0"] {{ background: {b0}; color: {t0}; border: {bw}px solid {edge}; padding: 3px 12px; font-weight: bold; }}
QToolButton[azione="1"] {{ background: {b1}; color: {t1}; border: {bw}px solid {edge}; padding: 3px 12px; font-weight: bold; }}
QToolButton[azione="2"] {{ background: {b2}; color: {t2}; border: {bw}px solid {edge}; padding: 3px 12px; font-weight: bold; }}
QToolButton[azione="3"] {{ background: {b3}; color: {t3}; border: {bw}px solid {edge}; padding: 3px 12px; font-weight: bold; }}
QToolButton[azione]:hover {{ border-color: {ink}; }}
QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit {{ background: {field};
               color: {ink}; border: {bw}px solid {ind}; border-radius: {rs}px;
               padding: 2px 22px 2px 6px; min-height: 1.3em;
               selection-background-color: {accent}; selection-color: {on_accent}; }}
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{ color: {muted}; background: {zebra}; }}
QComboBox::drop-down, QDateEdit::drop-down, QDateTimeEdit::drop-down {{
               subcontrol-origin: padding; subcontrol-position: center right;
               width: 20px; border: none; }}
QComboBox::down-arrow, QDateEdit::down-arrow, QDateTimeEdit::down-arrow {{
               image: url({giu}); width: 10px; height: 6px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: padding;
               subcontrol-position: top right; width: 18px; border: none;
               border-left: 1px solid {ind}; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: padding;
               subcontrol-position: bottom right; width: 18px; border: none;
               border-left: 1px solid {ind}; }}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{ background: {select}; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({su}); width: 8px; height: 5px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({giu}); width: 8px; height: 5px; }}
QComboBox QAbstractItemView {{ background: {card}; color: {ink}; border: 1px solid {edge};
               selection-background-color: {select}; selection-color: {ink}; }}
QCheckBox, QRadioButton {{ color: {ink}; spacing: 7px; }}
QCheckBox::indicator, QRadioButton::indicator, QListView::indicator, QGroupBox::indicator {{
               width: 14px; height: 14px; border: {ibw}px solid {ind}; background: {field}; }}
QCheckBox::indicator, QListView::indicator {{ border-radius: 3px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:checked, QListView::indicator:checked {{
               background: {accent}; image: url({spunta}); }}
QRadioButton::indicator:checked {{ background: {accent}; image: url({punto}); }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ border-color: {muted}; }}
QScrollBar:vertical {{ background: {zebra}; width: 12px; margin: 0; border: none; }}
QScrollBar:horizontal {{ background: {zebra}; height: 12px; margin: 0; border: none; }}
QScrollBar::handle:vertical {{ background: {muted}; border-radius: 5px; min-height: 28px; margin: 1px; }}
QScrollBar::handle:horizontal {{ background: {muted}; border-radius: 5px; min-width: 28px; margin: 1px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QGroupBox {{ border: 1px solid {edge}; border-radius: {rs}px; margin-top: 12px; padding-top: 6px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {muted}; }}
QToolBar {{ background: {bg}; border: none; spacing: 4px; }}
QStatusBar {{ background: {bg}; color: {muted}; }}
QDialog, QMessageBox {{ background: {bg}; }}
""".format(**v)
