"""Finestre del secondo blocco: forza dei pianeti e modello, ayanamsa, arco
Sole-Luna, gruppo, variazione ora, rilocazione, effemeridi grafiche,
calendario e ricerca estesa dei transiti, astrocartografia."""
from __future__ import annotations

import calendar
import datetime as dt

from PySide6.QtCore import QDate, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QDialog,
                               QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from . import geo
from .analysis_ui import TableDialog
from .astro import (ASPECT_GLYPHS, ASPECT_POINT_KEYS, ROMAN, SIGN_GLYPHS, SIGNS, Chart,
                    format_lon)
from .chart_widget import SYMBOL_FONTS, THEMES
from .extras import (AYANAMSAS, astro_lines, ayanamsa, daily_transits, graphic_ephemeris,
                     lines_near, phase_arc, phase_returns, planet_strength,
                     planetary_pattern, strength_by_sign)
from .predict import (BODY_INFO, MAJOR, format_jd, local_to_jd, transits_in_period,
                      year_start)
from .predict_ui import PlaceEdit, tz_caption

BODY_COLORS = {"sole": "#e0a800", "luna": "#8e8e93", "mercurio": "#2e9e44",
               "venere": "#d6408a", "marte": "#d0342c", "giove": "#1f6fd6",
               "saturno": "#6b4f2a", "urano": "#00a3a3", "nettuno": "#5b5bd6",
               "plutone": "#7a1fa2"}


def sym_font(px: int) -> QFont:
    f = QFont()
    f.setFamilies(SYMBOL_FONTS)
    f.setPixelSize(px)
    return f


# ---------------------------------------------------------------------------
def strength_dialog(chart: Chart, title: str, parent=None) -> TableDialog:
    d = TableDialog(f"Forza dei pianeti e modello planetario — {title}",
                    ["", "Pianeta", "Punti", "Da cosa deriva"], parent, (820, 560))
    d.symbol_cols = (0,)
    rows = planet_strength(chart)
    signs, elems = strength_by_sign(rows)
    name, why = planetary_pattern(chart)
    d.fill([[p.glyph, p.name, str(score), "; ".join(text)] for p, score, text in rows],
           f"<b>Modello planetario: {name}</b> ({why}).<br>"
           "Elementi: " + ", ".join(f"{n} {v}" for n, v in elems) + ".<br>"
           "Segni: " + ", ".join(f"{n} {v}" for n, v in sorted(signs, key=lambda x: -x[1])) + ".<br>"
           "<i>Punteggio proprio di Urania (dignità, angolarità, governo, aspetti): non è il "
           "metodo Viterbi né quello di Volguine.</i>")
    return d


def ayanamsa_dialog(chart: Chart, title: str, parent=None) -> TableDialog:
    d = TableDialog(f"Ayanamsa (zodiaco siderale) — {title}",
                    ["", "Punto", "Tropicale", "Siderale"], parent, (620, 620))
    d.symbol_cols = (0,)
    box = QComboBox()
    box.addItems(list(AYANAMSAS))
    d.add("Ayanamsa", box)
    d.top.addStretch(1)

    def run() -> None:
        ay = ayanamsa(chart.jd_ut, box.currentText())
        d.fill([[p.glyph, p.name, format_lon(p.lon), format_lon(p.lon - ay)]
                for p in chart.points],
               f"Correzione {box.currentText()}: {ay:.4f}° da sottrarre alle posizioni tropicali.")
    box.currentIndexChanged.connect(run)
    run()
    return d


class JonasDialog(TableDialog):
    def __init__(self, chart: Chart, title: str, tz: str, lon: float, parent=None):
        super().__init__(f"Arco di fase Sole-Luna — {title}",
                         [f"Ricorrenza ({tz_caption(tz)})"], parent, (520, 520))
        self.arc, self.tz, self.lon = phase_arc(chart), tz, lon
        self.start = QDateEdit(QDate.currentDate())
        self.start.setDisplayFormat("dd/MM/yyyy")
        self.start.setCalendarPopup(True)
        self.add("Dal", self.start)
        self.top.addStretch(1)
        self.start.dateChanged.connect(self.run)
        self.run()

    def run(self) -> None:
        d = self.start.date()
        jd0 = local_to_jd(d.year(), d.month(), d.day(), 0, 0, self.tz, self.lon)
        self.fill([[format_jd(jd, self.tz, self.lon)] for jd in phase_returns(self.arc, jd0)],
                  f"Arco Sole-Luna alla nascita: {self.arc:.2f}°. Sono le date in cui Sole e "
                  "Luna tornano alla stessa distanza. Solo il calcolo astronomico: non è "
                  "un'indicazione medica.")


# ---------------------------------------------------------------------------
class GroupDialog(QDialog):
    """Tema integrato di gruppo: fino a cinque persone, residenza comune."""

    def __init__(self, db, first, tz: str, archive_id, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tema integrato di gruppo")
        self.resize(460, 600)
        self.db, self.first = db, first
        self.members: list = []
        self.archive = QComboBox()
        for aid, name, n in db.archives():
            self.archive.addItem(f"{name} ({n})", aid)
        self.archive.setCurrentIndex(max(self.archive.findData(archive_id), 0))
        self.search = QLineEdit(placeholderText="Cerca nome…", clearButtonEnabled=True)
        self.list = QListWidget()
        self.place_edit = PlaceEdit(dict(name=first.place, country=first.country,
                                         lat=first.lat, lon=first.lon, tz_name=tz))
        self.count = QLabel()
        self.picked: dict[int, object] = {}
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText("Visualizza")
        self.bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        self.bb.accepted.connect(self.accept)
        self.bb.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow("Primo soggetto", QLabel(f"<b>{first.name}</b>"))
        form.addRow("Archivio", self.archive)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(QLabel("Spunta gli altri componenti (da uno a quattro):"))
        lay.addWidget(self.search)
        lay.addWidget(self.list, 1)
        lay.addWidget(self.count)
        res = QFormLayout()
        res.addRow("Residenza comune", self.place_edit)
        lay.addLayout(res)
        lay.addWidget(self.bb)
        self.archive.currentIndexChanged.connect(self.reload)
        self.search.textChanged.connect(self.reload)
        self.list.itemChanged.connect(self.changed)
        self.reload()

    @property
    def place(self) -> dict:
        return self.place_edit.place

    def reload(self, *_a) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for s in self.db.subjects(self.archive.currentData(), self.search.text()):
            if s.id == self.first.id:
                continue
            it = QListWidgetItem(f"{s.name}   ({s.date_text()})")
            it.setData(Qt.UserRole, s)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if s.id in self.picked else Qt.Unchecked)
            self.list.addItem(it)
        self.list.blockSignals(False)
        self.sync()

    def changed(self, it: QListWidgetItem) -> None:
        s = it.data(Qt.UserRole)
        if it.checkState() == Qt.Checked:
            self.picked[s.id] = s
        else:
            self.picked.pop(s.id, None)
        self.sync()

    def sync(self) -> None:
        n = len(self.picked)
        self.count.setText(f"Gruppo di {n + 1} persone" + ("" if n <= 4 else " — al massimo cinque"))
        self.bb.button(QDialogButtonBox.Ok).setEnabled(1 <= n <= 4)

    def accept(self) -> None:
        self.members = list(self.picked.values())
        super().accept()


class RelocationDialog(QDialog):
    def __init__(self, subject, tz: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Rilocazione")
        self.place_edit = PlaceEdit(dict(name=subject.place, country=subject.country,
                                         lat=subject.lat, lon=subject.lon, tz_name=tz))
        self.info = QLabel()
        self.place_edit.placeChosen.connect(self.show_place)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Visualizza")
        bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow("Tema", QLabel(f"<b>{subject.name}</b>"))
        form.addRow("Nuova località", self.place_edit)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(QLabel("Stesso istante, altra località: cambiano Ascendente e case, "
                             "non le posizioni dei pianeti."))
        lay.addWidget(self.info)
        lay.addWidget(bb)

    @property
    def place(self) -> dict:
        return self.place_edit.place

    def show_place(self, r: dict) -> None:
        self.info.setText(f"{r['name']} — {r['country']}  ({r['lat']:.2f}°, {r['lon']:.2f}°)")


class TimeShiftDialog(QDialog):
    """Variazione Ora Evento: sposta avanti e indietro l'istante del tema."""
    STEPS = [("1 minuto", 1), ("4 minuti (circa 1° di Ascendente)", 4), ("10 minuti", 10),
             ("1 ora", 60), ("1 giorno", 1440)]

    def __init__(self, on_shift, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Variazione ora evento")
        self.on_shift = on_shift
        self.total = 0
        self.step = QComboBox()
        for text, v in self.STEPS:
            self.step.addItem(text, v)
        self.step.setCurrentIndex(1)
        self.label = QLabel()
        back, fwd, zero = QPushButton("◀  Indietro"), QPushButton("Avanti  ▶"), QPushButton("Azzera")
        for b in (back, fwd):
            b.setAutoRepeat(True)
            b.setAutoRepeatInterval(120)
        back.clicked.connect(lambda: self.move(-1))
        fwd.clicked.connect(lambda: self.move(+1))
        zero.clicked.connect(lambda: self.move(0))
        row = QHBoxLayout()
        for w in (back, fwd, zero):
            row.addWidget(w)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        form.addRow("Incremento", self.step)
        lay.addLayout(form)
        lay.addLayout(row)
        lay.addWidget(self.label)
        self.move(0)

    def move(self, direction: int) -> None:
        self.total = 0 if direction == 0 else self.total + direction * self.step.currentData()
        text = self.on_shift(self.total)
        sign = "+" if self.total >= 0 else "−"
        m = abs(self.total)
        self.label.setText(f"Spostamento: {sign}{m // 1440}g {m % 1440 // 60}h {m % 60}m"
                           f"<br><b>{text}</b>")


# ---------------------------------------------------------------------------
class GraphPlot(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(760, 460)
        self.data: dict = {}
        self.natal: list = []
        self.modulus = 360.0
        self.jd0 = self.jd1 = 0.0
        self.months: list[tuple[float, str]] = []

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        fg = self.palette().windowText().color()
        faint = QColor(fg)
        faint.setAlpha(45)
        r = QRectF(self.rect()).adjusted(46, 10, -56, -26)
        p.setPen(QPen(fg, 1))
        p.drawRect(r)
        if not self.data:
            return
        mod = self.modulus
        X = lambda jd: r.left() + r.width() * (jd - self.jd0) / (self.jd1 - self.jd0)
        Y = lambda lon: r.top() + r.height() * ((lon % mod) / mod)
        small = p.font()
        small.setPixelSize(10)
        for jd, name in self.months:
            p.setPen(QPen(faint, 1))
            p.drawLine(QPointF(X(jd), r.top()), QPointF(X(jd), r.bottom()))
            p.setPen(fg)
            p.setFont(small)
            p.drawText(QRectF(X(jd), r.bottom() + 4, 40, 14), Qt.AlignLeft, name)
        steps = int(mod // 30)
        for i in range(steps + 1):
            y = r.top() + r.height() * i / steps
            p.setPen(QPen(faint, 1))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            if i < steps:
                if mod == 360:
                    p.setFont(sym_font(15))
                    p.setPen(QColor(THEMES["light"]["elements"][i % 4]))
                    p.drawText(QRectF(r.left() - 30, y, 26, r.height() / steps),
                               Qt.AlignCenter, SIGN_GLYPHS[i])
                else:
                    p.setFont(small)
                    p.setPen(fg)
                    p.drawText(QRectF(r.left() - 34, y - 6, 30, 12), Qt.AlignRight, f"{i * 30}°")
        for q in self.natal:                               # punti radicali: rette orizzontali
            p.setPen(QPen(fg, 1, Qt.DashLine))
            y = Y(q.lon)
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setFont(sym_font(13))
            p.drawText(QRectF(r.right() + 4, y - 9, 26, 18), Qt.AlignLeft | Qt.AlignVCenter, q.glyph)
        for key, pts in self.data.items():                 # pianeti di transito: curve
            p.setPen(QPen(QColor(BODY_COLORS[key]), 2))
            prev = None
            for jd, lon in pts:
                cur = QPointF(X(jd), Y(lon))
                if prev is not None and abs(cur.y() - prev.y()) < r.height() / 2:
                    p.drawLine(prev, cur)
                prev = cur
            p.setFont(sym_font(14))
            p.drawText(QRectF(r.right() + 30, Y(pts[-1][1]) - 9, 22, 18), Qt.AlignCenter,
                       BODY_INFO[key][2])
        p.end()


class GraphiScopeDialog(QDialog):
    def __init__(self, chart: Chart, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Effemeridi grafiche (Graphi-Scope) — {title}")
        self.chart = chart
        self.plot = GraphPlot()
        self.year = QSpinBox(minimum=1600, maximum=2999)
        self.year.setValue(dt.date.today().year)
        self.mod = QComboBox()
        for text, v in (("Zodiaco intero", 360.0), ("Modulo 90° (aspetti duri)", 90.0),
                        ("Modulo 30°", 30.0)):
            self.mod.addItem(text, v)
        self.checks = {}
        top = QHBoxLayout()
        top.addWidget(QLabel("Anno"))
        top.addWidget(self.year)
        top.addWidget(self.mod)
        for key in ("sole", "mercurio", "venere", "marte", "giove", "saturno", "urano",
                    "nettuno", "plutone"):
            cb = QCheckBox(BODY_INFO[key][0])
            cb.setStyleSheet(f"color: {BODY_COLORS[key]};")
            cb.setChecked(key in ("marte", "giove", "saturno", "urano", "nettuno", "plutone"))
            cb.toggled.connect(self.run)
            self.checks[key] = cb
            top.addWidget(cb)
        top.addStretch(1)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.plot, 1)
        lay.addWidget(QLabel("Curve colorate: pianeti di transito. Rette tratteggiate: punti del "
                             "tema. Dove una curva incrocia una retta c'è una congiunzione "
                             "(con il modulo 90°, anche quadrato e opposizione)."))
        self.year.valueChanged.connect(self.run)
        self.mod.currentIndexChanged.connect(self.run)
        self.run()

    def run(self) -> None:
        y = self.year.value()
        jd0, jd1 = year_start(y), year_start(y + 1)
        bodies = [k for k, cb in self.checks.items() if cb.isChecked()]
        self.plot.data = graphic_ephemeris(bodies, jd0, jd1, 1.0)
        self.plot.natal = [p for p in self.chart.points if p.key in ASPECT_POINT_KEYS]
        self.plot.modulus = self.mod.currentData()
        self.plot.jd0, self.plot.jd1 = jd0, jd1
        names = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
        self.plot.months = [(jd0 + (dt.date(y, m, 1) - dt.date(y, 1, 1)).days, names[m - 1])
                            for m in range(1, 13)]
        self.plot.update()


class MonthCalendarDialog(TableDialog):
    HARD, SOFT = ("quad", "opp"), ("trig", "sest")

    def __init__(self, chart: Chart, title: str, tz: str, lon: float, parent=None):
        super().__init__(f"Calendario mensile dei transiti — {title}",
                         ["Giorno", "Dissonanti", "Congiunzioni", "Armonici", "Bilancio"],
                         parent, (980, 720))
        self.chart, self.tz, self.lon = chart, tz, lon
        today = dt.date.today()
        self.month = QComboBox()
        self.month.addItems(["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno",
                             "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"])
        self.month.setCurrentIndex(today.month - 1)
        self.year = QSpinBox(minimum=1600, maximum=2999)
        self.year.setValue(today.year)
        self.orb = QDoubleSpinBox(minimum=0.5, maximum=5, decimals=1, singleStep=0.5, suffix="°")
        self.orb.setValue(1.0)
        self.fast = QCheckBox("Anche Sole, Mercurio, Venere")
        self.fast.setChecked(True)
        for label, w in (("", self.month), ("", self.year), ("  Orbita", self.orb), ("", self.fast)):
            self.add(label, w)
        self.top.addStretch(1)
        for w in (self.month, ):
            w.currentIndexChanged.connect(self.run)
        self.year.valueChanged.connect(self.run)
        self.orb.valueChanged.connect(self.run)
        self.fast.toggled.connect(self.run)
        self.run()

    def run(self) -> None:
        y, m = self.year.value(), self.month.currentIndex() + 1
        bodies = (["sole", "mercurio", "venere"] if self.fast.isChecked() else []) + [
            "marte", "giove", "saturno", "urano", "nettuno", "plutone"]
        name = {p.key: p.abbr for p in self.chart.points}
        rows = []
        for day in range(1, calendar.monthrange(y, m)[1] + 1):
            hits = daily_transits(self.chart, local_to_jd(y, m, day, 12, 0, self.tz, self.lon),
                                  self.orb.value(), bodies)
            cell = lambda keys: "  ".join(
                f"{BODY_INFO[t][1]} {ASPECT_GLYPHS[a]} {name[n]}" for t, a, n, _o in hits if a in keys)
            hard = sum(1 for h in hits if h[1] in self.HARD)
            soft = sum(1 for h in hits if h[1] in self.SOFT)
            wd = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"][dt.date(y, m, day).weekday()]
            rows.append([f"{day:02d} {wd}", cell(self.HARD), cell(("cong",)), cell(self.SOFT),
                         "−" * hard + " " + "+" * soft])
        self.fill(rows, "Transiti in orbita a mezzogiorno di ogni giorno (Luna esclusa). "
                        "Bilancio: un − per ogni quadrato o opposizione, un + per ogni "
                        "trigono o sestile.")


class TransiMasterDialog(TableDialog):
    """Ricerca estesa dei transiti: periodo, pianeti, aspetti e punti riceventi a scelta."""

    def __init__(self, chart: Chart, title: str, tz: str, lon: float, parent=None):
        super().__init__(f"Ricerca estesa dei transiti (Transi-Master) — {title}",
                         [f"Esatto ({tz_caption(tz)})", "Transito", "", "Aspetto", "Radix"],
                         parent, (860, 760))
        self.symbol_cols = (2,)
        self.chart, self.tz, self.lon = chart, tz, lon
        y = dt.date.today().year
        self.d0, self.d1 = QDateEdit(QDate(y, 1, 1)), QDateEdit(QDate(y, 12, 31))
        for w in (self.d0, self.d1):
            w.setDisplayFormat("dd/MM/yyyy")
            w.setCalendarPopup(True)
        go = QPushButton("Cerca")
        go.clicked.connect(self.run)
        for label, w in (("Dal", self.d0), ("al", self.d1), ("", go)):
            self.add(label, w)
        self.top.addStretch(1)

        def group(title_, items, checked):
            box, grid, checks = QGroupBox(title_), QGridLayout(), {}
            for i, (key, text) in enumerate(items):
                cb = QCheckBox(text)
                cb.setChecked(key in checked)
                checks[key] = cb
                grid.addWidget(cb, i // 7, i % 7)
            box.setLayout(grid)
            self.layout().insertWidget(self.layout().count() - 2, box)
            return checks
        bodies = ["luna", "sole", "mercurio", "venere", "marte", "giove", "saturno", "urano",
                  "nettuno", "plutone"]
        self.bodies = group("Pianeti transitanti", [(k, BODY_INFO[k][0]) for k in bodies],
                            bodies[4:])
        self.aspects = group("Aspetti", [(a[0], a[1]) for a in MAJOR], [a[0] for a in MAJOR])
        self.targets = group("Punti riceventi",
                             [(p.key, p.name) for p in chart.points if p.key in ASPECT_POINT_KEYS],
                             ASPECT_POINT_KEYS)
        # quattro punti zodiacali liberi (P, Q, R, S), come nel Transi-Clock
        box, row = QGroupBox("Punti zodiacali liberi"), QHBoxLayout()
        self.free = []
        for name in "PQRS":
            cb = QCheckBox(name)
            deg = QSpinBox(minimum=0, maximum=29, suffix="°")
            sign = QComboBox()
            sign.addItems([s[:3] for s in SIGNS])
            for w in (cb, deg, sign):
                row.addWidget(w)
            row.addSpacing(10)
            self.free.append((name, cb, deg, sign))
        row.addStretch(1)
        box.setLayout(row)
        self.layout().insertWidget(self.layout().count() - 2, box)

    def run(self) -> None:
        a, b = self.d0.date(), self.d1.date()
        jd0 = local_to_jd(a.year(), a.month(), a.day(), 0, 0, self.tz, self.lon)
        jd1 = local_to_jd(b.year(), b.month(), b.day(), 23, 59, self.tz, self.lon)
        if jd1 <= jd0 or jd1 - jd0 > 366 * 30:
            self.note.setText("Periodo non valido (al massimo 30 anni).")
            return
        bodies = [k for k, cb in self.bodies.items() if cb.isChecked()]
        asp = {k for k, cb in self.aspects.items() if cb.isChecked()}
        tgt = {k for k, cb in self.targets.items() if cb.isChecked()}
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            extra = [(sign.currentIndex() * 30.0 + deg.value(),
                      f"Punto {name} ({deg.value()}° {SIGNS[sign.currentIndex()]})")
                     for name, cb, deg, sign in self.free if cb.isChecked()]
            hits = [h for h in transits_in_period(self.chart, jd0, jd1, bodies, 0.0, extra)
                    if h.akey in asp and (h.nkey in tgt or h.nkey.startswith("Punto "))]
        finally:
            QGuiApplication.restoreOverrideCursor()
        self.fill([[format_jd(h.jd, self.tz, self.lon), h.tname, h.glyph, h.aname, h.nname]
                   for h in hits], f"{len(hits)} transiti esatti nel periodo.")


# ---------------------------------------------------------------------------
class WorldMap(QWidget):
    LAT0, LAT1 = -60.0, 75.0

    def __init__(self):
        super().__init__()
        self.setMinimumSize(900, 440)
        self.setMouseTracking(True)
        self.lines: dict = {}
        self.visible: set = set()
        self.marker: tuple[float, float] | None = None
        self.hover = None
        self.cities = geo.city_points(30000)

    def area(self) -> QRectF:
        return QRectF(self.rect()).adjusted(6, 6, -6, -6)

    def xy(self, lat: float, lon: float) -> QPointF:
        r = self.area()
        return QPointF(r.left() + r.width() * (lon + 180) / 360,
                       r.top() + r.height() * (self.LAT1 - lat) / (self.LAT1 - self.LAT0))

    def mouseMoveEvent(self, e) -> None:
        r = self.area()
        lon = (e.position().x() - r.left()) / r.width() * 360 - 180
        lat = self.LAT1 - (e.position().y() - r.top()) / r.height() * (self.LAT1 - self.LAT0)
        if self.hover:
            self.hover(lat, lon)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        fg = self.palette().windowText().color()
        r = self.area()
        p.setPen(QPen(fg, 1))
        p.drawRect(r)
        p.setClipRect(r)
        dot = QColor(fg)
        dot.setAlpha(110)
        p.setPen(QPen(dot, 1.6))
        for lat, lon in self.cities:               # le citta' disegnano i continenti
            if self.LAT0 <= lat <= self.LAT1:
                p.drawPoint(self.xy(lat, lon))
        grid = QColor(fg)
        grid.setAlpha(40)
        p.setPen(QPen(grid, 1))
        for lon in range(-150, 180, 30):
            p.drawLine(self.xy(self.LAT1, lon), self.xy(self.LAT0, lon))
        p.drawLine(self.xy(0, -180), self.xy(0, 180))
        for key, d in self.lines.items():
            if key not in self.visible:
                continue
            col = QColor(BODY_COLORS[key])
            glyph = BODY_INFO[key][2]
            for name, style in (("mc", Qt.SolidLine), ("ic", Qt.DashLine)):
                p.setPen(QPen(col, 2, style))
                p.drawLine(self.xy(self.LAT1, d[name]), self.xy(self.LAT0, d[name]))
                p.setFont(sym_font(13))
                top = self.xy(self.LAT1, d[name])
                p.drawText(QRectF(top.x() + 2, top.y() + 2 + (16 if name == "ic" else 0), 44, 16),
                           Qt.AlignLeft, f"{glyph}{name.upper()}")
            for name, style in (("asc", Qt.SolidLine), ("dsc", Qt.DashLine)):
                p.setPen(QPen(col, 1.6, style))
                prev = None
                for lat, lon in d[name]:
                    cur = self.xy(lat, lon)
                    if prev is not None and abs(cur.x() - prev.x()) < r.width() / 3:
                        p.drawLine(prev, cur)
                    prev = cur
                eq = min(d[name], key=lambda t: abs(t[0]))
                c = self.xy(*eq)
                p.setFont(sym_font(13))
                p.drawText(QRectF(c.x() + 3, c.y() - 8, 44, 16), Qt.AlignLeft,
                           f"{glyph}{'AS' if name == 'asc' else 'DS'}")
        if self.marker:
            c = self.xy(*self.marker)
            p.setPen(QPen(fg, 2))
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(c, 4, 4)
        p.end()


class AstroMapDialog(QDialog):
    def __init__(self, chart: Chart, subject, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Astrocartografia — {subject.name}")
        self.lines = astro_lines(chart.jd_ut)
        self.map = WorldMap()
        self.map.lines = self.lines
        self.map.marker = (subject.lat, subject.lon)
        self.pos = QLabel()
        self.near = QLabel()
        self.near.setWordWrap(True)
        self.map.hover = lambda lat, lon: self.pos.setText(
            f"{abs(lat):.1f}°{'N' if lat >= 0 else 'S'}  {abs(lon):.1f}°{'E' if lon >= 0 else 'W'}")
        top = QHBoxLayout()
        self.checks = {}
        for key in self.lines:
            cb = QCheckBox(BODY_INFO[key][0])
            cb.setStyleSheet(f"color: {BODY_COLORS[key]};")
            cb.setChecked(True)
            cb.toggled.connect(self.sync)
            self.checks[key] = cb
            top.addWidget(cb)
        top.addStretch(1)
        top.addWidget(self.pos)
        self.place = PlaceEdit(dict(name=subject.place, country=subject.country,
                                    lat=subject.lat, lon=subject.lon, tz_name=""))
        self.place.placeChosen.connect(self.show_place)
        row = QHBoxLayout()
        row.addWidget(QLabel("Località da esaminare"))
        row.addWidget(self.place, 1)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.map, 1)
        lay.addLayout(row)
        lay.addWidget(self.near)
        lay.addWidget(QLabel("Linee continue: pianeta al Medio Cielo (verticali) o all'Ascendente "
                             "(curve). Tratteggiate: Fondo Cielo e Discendente. I puntini sono le "
                             "città del mondo."))
        self.sync()
        self.show_place(self.place.place)

    def sync(self) -> None:
        self.map.visible = {k for k, cb in self.checks.items() if cb.isChecked()}
        self.map.update()

    def show_place(self, r: dict) -> None:
        self.map.marker = (r["lat"], r["lon"])
        self.map.update()
        found = lines_near(self.lines, r["lat"], r["lon"], 5.0)
        self.near.setText(f"<b>{r['name']}</b>: " + (", ".join(
            f"{BODY_INFO[k][0]} {name} a {d:.1f}°" for k, name, d in found)
            if found else "nessuna linea entro 5° di longitudine."))
