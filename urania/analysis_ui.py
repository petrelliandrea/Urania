"""Finestre delle analisi: stelle fisse, parti arabe, midpoint, distanze,
coordinate, lunazioni, effemeridi, bioritmi, ricerche in archivio."""
from __future__ import annotations

import datetime as dt
import math

from PySide6.QtCore import QDate, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QDoubleSpinBox,
                               QFormLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox,
                               QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
                               QWidget)

from .analysis import (CYCLES, arabic_parts, biorhythm, biorhythm_affinity, coordinates,
                       ephemeris, fixed_stars, grid_points, lunations, matches,
                       midpoint_trees, near_midpoint, prenatal_new_moon)
from .astro import (ASPECTS, ASPECT_POINT_KEYS, ROMAN, SIGNS, Chart, angdiff, compute_chart,
                    format_lon, julian_day)
from .chart_widget import SYMBOL_FONTS
from .predict import BODY_ID, BODY_INFO, format_jd, local_to_jd, year_start
from .predict_ui import result_table, save_table, set_rows, tz_caption


class TableDialog(QDialog):
    """Finestra generica: controlli in alto, tabella, nota e pulsante Salva."""

    def __init__(self, title: str, headers: list[str], parent=None, size=(700, 600)):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(*size)
        self.symbol_cols: tuple = ()
        self.top = QHBoxLayout()
        self.table = result_table(headers)
        self.note = QLabel()
        self.note.setWordWrap(True)
        save = QPushButton("Salva…")
        save.clicked.connect(lambda: save_table(self, self.table, title, title + ".txt"))
        bottom = QHBoxLayout()
        bottom.addWidget(self.note, 1)
        bottom.addWidget(save)
        lay = QVBoxLayout(self)
        lay.addLayout(self.top)
        lay.addWidget(self.table, 1)
        lay.addLayout(bottom)

    def add(self, label: str, widget: QWidget) -> None:
        if label:
            self.top.addWidget(QLabel(label))
        self.top.addWidget(widget)

    def fill(self, rows: list[list[str]], note: str = "") -> None:
        set_rows(self.table, rows, self.symbol_cols)
        self.note.setText(note)


def matrix_table(points: list, cell) -> QTableWidget:
    """Tabella a doppia entrata sui punti del tema; cell(p, q) -> testo."""
    t = QTableWidget(len(points), len(points))
    sym = QFont()
    sym.setFamilies(SYMBOL_FONTS)
    sym.setPointSize(t.font().pointSize() + 2)
    for i, p in enumerate(points):
        for make in (t.setHorizontalHeaderItem, t.setVerticalHeaderItem):
            h = QTableWidgetItem(p.glyph)
            h.setFont(sym)
            h.setToolTip(p.name)
            make(i, h)
        for j, q in enumerate(points):
            it = QTableWidgetItem("" if i == j else cell(p, q))
            it.setTextAlignment(Qt.AlignCenter)
            it.setToolTip(f"{p.name} / {q.name}")
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            t.setItem(i, j, it)
    t.resizeColumnsToContents()
    return t


# ---------------------------------------------------------------------------
def _settings():
    from PySide6.QtCore import QSettings
    return QSettings("Urania", "Urania")


def _load(key: str, default):
    import json
    try:
        return json.loads(_settings().value(key, "") or "null") or default
    except (ValueError, TypeError):
        return default


def _save(key: str, value) -> None:
    import json
    _settings().setValue(key, json.dumps(value))


def stars_dialog(chart: Chart, title: str, parent=None) -> TableDialog:
    d = TableDialog(f"Stelle fisse — {title}",
                    ["", "Punto", "Stella", "Posizione", "Latitudine", "Magnitudine", "Scarto"],
                    parent)
    d.symbol_cols = (0,)
    orb = QDoubleSpinBox(minimum=0.1, maximum=5, decimals=1, singleStep=0.1, suffix="°")
    orb.setValue(1.0)
    mag = QDoubleSpinBox(minimum=0, maximum=6, decimals=1, singleStep=0.5)
    mag.setValue(2.5)
    drop = QPushButton("Escludi la stella selezionata")
    back = QPushButton("Riattiva tutte")
    d.add("Orbita", orb)
    d.add("  Magnitudine fino a", mag)
    d.add("", drop)
    d.add("", back)
    d.top.addStretch(1)
    d.hits = []

    def run() -> None:
        excluded = set(_load("stars_excluded", []))
        d.hits = fixed_stars(chart, orb.value(), mag.value(), excluded)
        d.fill([[h.point.glyph, h.point.name, h.star, format_lon(h.lon), f"{h.lat:+.2f}°",
                 f"{h.mag:.2f}", f"{h.orb:.2f}°"] for h in d.hits],
               f"{len(d.hits)} congiunzioni in longitudine"
               + (f"; {len(excluded)} stelle escluse" if excluded else "") + ". Le stelle più "
               "deboli della magnitudine indicata non compaiono, tranne gli ammassi classici "
               "(Pleiadi, Presepe…).")

    def exclude() -> None:
        r = d.table.currentRow()
        if 0 <= r < len(d.hits):
            _save("stars_excluded", sorted(set(_load("stars_excluded", [])) | {d.hits[r].code}))
            run()

    def restore() -> None:
        _save("stars_excluded", [])
        run()
    drop.clicked.connect(exclude)
    back.clicked.connect(restore)
    orb.valueChanged.connect(run)
    mag.valueChanged.connect(run)
    run()
    return d


class PartsChoiceDialog(QDialog):
    """Selezione delle parti arabe da mostrare e aggiunta di parti proprie."""
    TERMS = [("sole", "Sole"), ("luna", "Luna"), ("mercurio", "Mercurio"), ("venere", "Venere"),
             ("marte", "Marte"), ("giove", "Giove"), ("saturno", "Saturno"), ("urano", "Urano"),
             ("nettuno", "Nettuno"), ("plutone", "Plutone"), ("nodo", "Nodo Lunare"),
             ("mc", "Medio Cielo"), ("dsc", "Discendente"), ("c8", "cuspide VIII"),
             ("c9", "cuspide IX")]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Selezione delle parti arabe")
        self.resize(460, 620)
        from PySide6.QtWidgets import QDialogButtonBox, QLineEdit, QListWidget, QListWidgetItem
        from .analysis import ARABIC_PARTS
        self.custom = [list(c) for c in _load("parts_custom", [])]
        hidden = set(_load("parts_hidden", []))
        self.list = QListWidget()
        for name, _a, _b in list(ARABIC_PARTS) + [tuple(c) for c in self.custom]:
            it = QListWidgetItem(name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked if name in hidden else Qt.Checked)
            self.list.addItem(it)
        self.name = QLineEdit(placeholderText="Nome della nuova parte")
        self.a, self.b = QComboBox(), QComboBox()
        for key, text in self.TERMS:
            self.a.addItem(text, key)
            self.b.addItem(text, key)
        add = QPushButton("Aggiungi")
        add.clicked.connect(self.add)
        row = QHBoxLayout()
        for w in (QLabel("ASC +"), self.a, QLabel("−"), self.b, add):
            row.addWidget(w)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Spunta le parti da mostrare:"))
        lay.addWidget(self.list, 1)
        lay.addWidget(QLabel("Aggiungi una parte tua:"))
        lay.addWidget(self.name)
        lay.addLayout(row)
        lay.addWidget(bb)

    def add(self) -> None:
        from PySide6.QtWidgets import QListWidgetItem
        name = self.name.text().strip()
        if not name or self.a.currentData() == self.b.currentData():
            return
        self.custom.append([name, self.a.currentData(), self.b.currentData()])
        it = QListWidgetItem(name)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked)
        self.list.addItem(it)
        self.name.clear()

    def accept(self) -> None:
        _save("parts_custom", self.custom)
        _save("parts_hidden", [self.list.item(i).text() for i in range(self.list.count())
                               if self.list.item(i).checkState() != Qt.Checked])
        super().accept()


def parts_dialog(chart: Chart, title: str, parent=None) -> TableDialog:
    d = TableDialog(f"Parti arabe — {title}", ["Parte", "Formula", "Posizione", "Casa"], parent)
    choose = QPushButton("Scegli le parti…")
    d.add("", choose)
    d.top.addStretch(1)

    def run() -> None:
        rows = arabic_parts(chart, set(_load("parts_hidden", [])), _load("parts_custom", []))
        d.fill([[n, f, format_lon(lon), ROMAN[h - 1]] for n, f, lon, h in rows],
               "Formule diurne, applicate allo stesso modo ai temi notturni.")

    def pick() -> None:
        if PartsChoiceDialog(d).exec() == QDialog.Accepted:
            run()
    choose.clicked.connect(pick)
    run()
    return d


def coordinates_dialog(chart: Chart, title: str, parent=None) -> TableDialog:
    d = TableDialog(f"Coordinate planetarie — {title}",
                    ["", "Punto", "Longitudine", "Latitudine", "Asc. retta", "Declinazione",
                     "Azimut", "Altezza"], parent, (760, 600))
    d.symbol_cols = (0,)
    d.fill([[p.glyph, p.name, f"{p.lon:.4f}°", f"{p.lat:+.4f}°", f"{ra:.4f}°", f"{de:+.4f}°",
             f"{az:.2f}°", f"{alt:+.2f}°"] for p, ra, de, az, alt in coordinates(chart)],
           "Azimut misurato da Nord verso Est; altezza positiva sopra l'orizzonte.")
    return d


class MidpointDialog(QDialog):
    def __init__(self, chart: Chart, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Midpoint e distanze — {title}")
        self.resize(900, 640)
        self.chart = chart
        pts = grid_points(chart)

        def short(lon: float) -> str:
            total = int(round(lon * 60)) % 21600
            return f"{total % 1800 // 60:02d}{SIGNS[total // 1800][:3]}{total % 60:02d}"

        tabs = QTabWidget()
        tabs.addTab(matrix_table(pts, lambda p, q: short(near_midpoint(p.lon, q.lon))),
                    "Griglia midpoint")
        tabs.addTab(matrix_table(pts, lambda p, q: f"{angdiff(p.lon, q.lon):.1f}"),
                    "Distanze zodiacali")
        self.trees = TableDialog("Alberi midpoint", ["", "Punto", "=", "Midpoint", "Scarto"], self)
        self.trees.symbol_cols = (0,)
        self.orb = QDoubleSpinBox(minimum=0.1, maximum=3, decimals=1, singleStep=0.1, suffix="°")
        self.orb.setValue(1.0)
        self.trees.add("Orbita", self.orb)
        self.trees.top.addStretch(1)
        self.trees.setWindowFlags(Qt.Widget)
        tabs.addTab(self.trees, "Alberi midpoint")
        lay = QVBoxLayout(self)
        lay.addWidget(tabs)
        self.orb.valueChanged.connect(self.run)
        self.run()

    def run(self) -> None:
        rows = midpoint_trees(self.chart, self.orb.value())
        self.trees.fill([[p.glyph, p.name, "=", f"{a.name} / {b.name}", f"{d:.2f}°"]
                         for p, a, b, d in rows],
                        f"{len(rows)} figure. Il punto cade sul midpoint o a 45°, 90°, 135°, "
                        "180° da esso.")


# ---------------------------------------------------------------------------
class LunationsDialog(TableDialog):
    def __init__(self, tz: str, lon: float, jd_birth: float | None, parent=None):
        super().__init__("Lunazioni ed eclissi",
                         [f"Data ({tz_caption(tz)})", "Fase", "Posizione della Luna", "Eclissi"],
                         parent)
        self.tz, self.lon, self.jd_birth = tz, lon, jd_birth
        self.chosen: tuple[float, str] | None = None
        self.jds: list[float] = []
        self.year = QSpinBox(minimum=1, maximum=3000)
        self.year.setValue(dt.date.today().year)
        self.quarters = QCheckBox("Anche i quarti")
        show = QPushButton("Tema della lunazione selezionata")
        show.clicked.connect(self.pick)
        self.add("Anno", self.year)
        self.add("", self.quarters)
        self.add("", show)
        if jd_birth is not None:
            pre = QPushButton("Luna Nuova prima della nascita")
            pre.clicked.connect(self.pick_prenatal)
            self.add("", pre)
        self.top.addStretch(1)
        self.year.valueChanged.connect(self.run)
        self.quarters.toggled.connect(self.run)
        self.run()

    def run(self) -> None:
        y = self.year.value()
        found = lunations(year_start(y), year_start(y + 1), self.quarters.isChecked())
        self.jds = [f[0] for f in found]
        self.names = [f[1] for f in found]
        self.fill([[format_jd(jd, self.tz, self.lon), name, format_lon(lon), note]
                   for jd, name, lon, note in found],
                  f"{sum(1 for f in found if f[3])} eclissi nel {y}.")

    def pick(self) -> None:
        r = self.table.currentRow()
        if r >= 0:
            self.chosen = (self.jds[r], self.names[r])
            self.accept()

    def pick_prenatal(self) -> None:
        self.chosen = (prenatal_new_moon(self.jd_birth), "Luna Nuova prima della nascita")
        self.accept()


class EphemerisDialog(TableDialog):
    STEPS = [("Un giorno", 1.0), ("Dodici ore", 0.5), ("Sei ore", 0.25), ("Un'ora", 1 / 24),
             ("Una settimana", 7.0), ("Dieci giorni", 10.0), ("Un mese (30 giorni)", 30.0)]

    def __init__(self, parent=None):
        super().__init__("Calcolo effemeridi", ["Data (GMT)", "Posizione", "Longitudine",
                                                "Moto giornaliero", ""], parent)
        self.body = QComboBox()
        for key in BODY_ID:
            self.body.addItem(BODY_INFO[key][0] + (" (medio)" if key == "nodo" else ""), key)
        self.body.addItem("Nodo Lunare (vero)", "nodovero")
        self.body.addItem("Luna Nera", "lunanera")
        self.step = QComboBox()
        for text, v in self.STEPS:
            self.step.addItem(text, v)
        self.start = QDateEdit(QDate.currentDate())
        self.start.setDisplayFormat("dd/MM/yyyy")
        self.start.setCalendarPopup(True)
        self.rows = QSpinBox(minimum=5, maximum=400)
        self.rows.setValue(40)
        for label, w in (("Elemento", self.body), ("  Passo", self.step),
                         ("  Dal", self.start), ("  Righe", self.rows)):
            self.add(label, w)
        self.top.addStretch(1)
        self.body.currentIndexChanged.connect(self.run)
        self.step.currentIndexChanged.connect(self.run)
        self.start.dateChanged.connect(self.run)
        self.rows.valueChanged.connect(self.run)
        self.run()

    def run(self) -> None:
        d = self.start.date()
        jd0 = julian_day(d.year(), d.month(), d.day(), 0, 0, 0.0)
        step = self.step.currentData()
        data = ephemeris(self.body.currentData(), jd0, step, self.rows.value())
        self.fill([[format_jd(jd, "", 0.0, step < 1), format_lon(lon), f"{lon:.4f}°",
                    f"{sp:+.4f}°", "R" if sp < 0 else ""] for jd, lon, sp in data],
                  "Posizioni riferite all'ora di Greenwich, confrontabili con le effemeridi a stampa.")


# ---------------------------------------------------------------------------
class BioPlot(QWidget):
    COLORS = ["#d0342c", "#1f6fd6", "#2e7d32"]

    def __init__(self):
        super().__init__()
        self.setMinimumSize(640, 300)
        self.day0 = 0.0
        self.start = dt.date.today()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        fg = self.palette().windowText().color()
        r = QRectF(self.rect()).adjusted(34, 12, -10, -28)
        days = 31
        p.setPen(QPen(fg, 1))
        p.drawRect(r)
        p.drawLine(QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y()))
        f = p.font()
        f.setPixelSize(10)
        p.setFont(f)
        for i in range(days):
            x = r.left() + r.width() * i / (days - 1)
            col = QColor(fg)
            col.setAlpha(40)
            p.setPen(QPen(col, 1))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            if i % 2 == 0:
                p.setPen(fg)
                day = self.start + dt.timedelta(days=i)
                p.drawText(QRectF(x - 14, r.bottom() + 4, 28, 14), Qt.AlignCenter, f"{day.day}")
        for c, color in enumerate(self.COLORS):
            p.setPen(QPen(QColor(color), 2))
            prev = None
            for k in range(days * 8 - 7):
                d = k / 8
                v = biorhythm(self.day0 + d)[c]
                pt = QPointF(r.left() + r.width() * d / (days - 1),
                             r.center().y() - v * r.height() / 2 * 0.94)
                if prev:
                    p.drawLine(prev, pt)
                prev = pt
        p.end()


class BiorhythmDialog(QDialog):
    def __init__(self, natal, partner=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Bioritmi — {natal.name}")
        self.natal = natal
        self.plot = BioPlot()
        self.start = QDateEdit(QDate.currentDate())
        self.start.setDisplayFormat("dd/MM/yyyy")
        self.start.setCalendarPopup(True)
        self.values = QLabel()
        legend = "   ".join(f"<span style='color:{c}'>■</span> {n} ({per} giorni)"
                            for (n, per), c in zip(CYCLES, BioPlot.COLORS))
        top = QHBoxLayout()
        top.addWidget(QLabel("31 giorni dal"))
        top.addWidget(self.start)
        top.addStretch(1)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.plot, 1)
        lay.addWidget(QLabel(legend))
        lay.addWidget(self.values)
        if partner is not None:
            da, db = self.days(natal, dt.date.today()), self.days(partner, dt.date.today())
            aff = biorhythm_affinity(da, db)
            lay.addWidget(QLabel(
                f"<b>Bioritmi di coppia con {partner.name}</b>: "
                + ", ".join(f"{n} {v:.0f}%" for (n, _p), v in zip(CYCLES, aff))
                + f" — media {sum(aff) / 3:.0f}%"))
        self.start.dateChanged.connect(self.run)
        self.run()

    @staticmethod
    def days(subject, day: dt.date) -> float:
        try:
            return (day - dt.date(subject.year, subject.month, subject.day)).days
        except ValueError:
            return 0.0

    def run(self) -> None:
        d = self.start.date()
        day = dt.date(d.year(), d.month(), d.day())
        self.plot.start = day
        self.plot.day0 = self.days(self.natal, day)
        self.plot.update()
        v = biorhythm(self.plot.day0)
        self.values.setText(f"Il {day:%d/%m/%Y}: " + ", ".join(
            f"{n} {x * 100:+.0f}%" for (n, _p), x in zip(CYCLES, v)))


# ---------------------------------------------------------------------------
class ArchiveSearchDialog(TableDialog):
    """Ricerche su archivi: nascite tra due date, pianeta in segno o casa, aspetto."""

    def __init__(self, db, archive_id, parent=None):
        super().__init__("Ricerca negli archivi", ["Nome", "Nascita", "Località"], parent,
                         (760, 680))
        self.db = db
        self.subjects: list = []
        self.chosen = None
        self.archive = QComboBox()
        for aid, name, n in db.archives():
            self.archive.addItem(f"{name} ({n})", aid)
        self.archive.setCurrentIndex(max(self.archive.findData(archive_id), 0))
        names = [(BODY_INFO[k][0], k) for k in BODY_ID] + [("Ascendente", "asc"),
                                                           ("Medio Cielo", "mc")]

        def combo(items, none="(qualsiasi)"):
            c = QComboBox()
            c.addItem(none, None)
            for text, data in items:
                c.addItem(text, data)
            return c

        self.use_dates = QCheckBox("Nati tra il")
        self.d0, self.d1 = QDateEdit(QDate(1900, 1, 1)), QDateEdit(QDate.currentDate())
        for w in (self.d0, self.d1):
            w.setDisplayFormat("dd/MM/yyyy")
        self.p_sign, self.sign = combo(names), combo([(s, i) for i, s in enumerate(SIGNS)])
        self.p_house, self.house = combo(names[:11]), combo([(ROMAN[i], i + 1) for i in range(12)])
        self.a1, self.asp, self.a2 = combo(names), combo(
            [(a[1], a[0]) for a in ASPECTS if a[4]]), combo(names)
        form = QFormLayout()
        form.addRow("Archivio", self.archive)
        row = QHBoxLayout()
        for w in (self.d0, QLabel("e il"), self.d1):
            row.addWidget(w)
        row.addStretch(1)
        form.addRow(self.use_dates, row)
        for label, ws in (("Punto nel segno", (self.p_sign, self.sign)),
                          ("Pianeta in casa", (self.p_house, self.house)),
                          ("Aspetto", (self.a1, self.asp, self.a2))):
            row = QHBoxLayout()
            for w in ws:
                row.addWidget(w)
            row.addStretch(1)
            form.addRow(label, row)
        go = QPushButton("Cerca")
        go.setDefault(True)
        go.clicked.connect(self.run)
        open_ = QPushButton("Apri il soggetto selezionato")
        open_.clicked.connect(self.pick)
        row = QHBoxLayout()
        row.addWidget(go)
        row.addWidget(open_)
        row.addStretch(1)
        self.layout().insertLayout(0, form)
        self.layout().insertLayout(1, row)
        self.table.itemDoubleClicked.connect(lambda _i: self.pick())

    def run(self) -> None:
        ps = (self.p_sign.currentData(), self.sign.currentData())
        ph = (self.p_house.currentData(), self.house.currentData())
        asp = (self.a1.currentData(), self.asp.currentData(), self.a2.currentData())
        ps = ps if None not in ps else None
        ph = ph if None not in ph else None
        asp = asp if None not in asp else None
        d0 = (self.d0.date().year(), self.d0.date().month(), self.d0.date().day())
        d1 = (self.d1.date().year(), self.d1.date().month(), self.d1.date().day())
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            found = []
            for s in self.db.subjects(self.archive.currentData()):
                if self.use_dates.isChecked() and not d0 <= (s.year, s.month, s.day) <= d1:
                    continue
                if ps or ph or asp:
                    ch = compute_chart(julian_day(s.year, s.month, s.day, s.hour, s.minute,
                                                  s.utc_offset, s.calendar), s.lat, s.lon)
                    if not matches(ch, ps, ph, asp):
                        continue
                found.append(s)
        finally:
            QGuiApplication.restoreOverrideCursor()
        self.subjects = found
        self.fill([[s.name, s.date_text(), s.place] for s in found],
                  f"{len(found)} soggetti trovati. Case secondo Placido, aspetti con le "
                  "orbite del set A.")

    def pick(self) -> None:
        r = self.table.currentRow()
        if 0 <= r < len(self.subjects):
            self.chosen = self.subjects[r]
            self.accept()
