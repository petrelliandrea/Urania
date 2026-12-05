"""Finestre per rivoluzioni e transiti."""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QDateTime, QStringListModel, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QCompleter, QDateEdit, QDateTimeEdit,
    QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
    QRadioButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import geo
from .astro import ASPECT_GLYPHS, ASPECT_POINT_KEYS, SIGNS, Chart, format_lon
from .chart_widget import SYMBOL_FONTS
from .predict import (BODY_ID, BODY_INFO, MAJOR, aspect_targets, format_jd, local_to_jd,
                      returns_in_year, search_transits, solar_return, transits_in_period,
                      year_start)

RETURN_KINDS = [("Rivoluzione Solare", "sole"), ("Rivoluzione Lunare", "luna"),
                ("Rivoluzione di Mercurio", "mercurio"),
                ("Rivoluzione di Venere", "venere"), ("Rivoluzione di Marte", "marte")]


class PlaceEdit(QLineEdit):
    """Casella con ricerca nell'archivio localita'."""
    placeChosen = Signal(dict)

    def __init__(self, place: dict, parent=None):
        super().__init__(place["name"], parent)
        self.place = place
        self._found: dict[str, dict] = {}
        self._model = QStringListModel(self)
        comp = QCompleter(self._model, self)
        comp.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        comp.setMaxVisibleItems(14)
        comp.activated.connect(self._chosen)
        self.setCompleter(comp)
        self.textEdited.connect(self._typed)

    def _typed(self, text: str) -> None:
        found = geo.search(text, 40)
        self._found = {r["label"]: r for r in found}
        self._model.setStringList(list(self._found))
        if found:
            self.completer().complete()

    def _chosen(self, label: str) -> None:
        r = self._found.get(label)
        if r is None:
            return
        self.place = r
        QTimer.singleShot(0, lambda: self.setText(r["name"]))
        self.placeChosen.emit(r)


def result_table(headers: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


def set_rows(table: QTableWidget, rows: list[list[str]], symbol_cols=()) -> None:
    sym = QFont()
    sym.setFamilies(SYMBOL_FONTS)
    sym.setPointSize(table.font().pointSize() + 3)
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            it = QTableWidgetItem(text)
            if c in symbol_cols:
                it.setFont(sym)
                it.setTextAlignment(Qt.AlignCenter)
            table.setItem(r, c, it)


def save_table(parent: QWidget, table: QTableWidget, title: str, default: str) -> None:
    path, _ = QFileDialog.getSaveFileName(parent, "Salva", default, "*.txt")
    if not path:
        return
    cols = range(table.columnCount())
    lines = [title, "", "\t".join(table.horizontalHeaderItem(c).text() for c in cols)]
    for r in range(table.rowCount()):
        lines.append("\t".join(table.item(r, c).text() for c in cols))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def tz_caption(tz: str) -> str:
    return f"ora di {tz}" if tz else "ora locale media"


# ---------------------------------------------------------------------------
class ReturnsDialog(QDialog):
    def __init__(self, natal, chart: Chart, tz: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Rivoluzione")
        self.setMinimumWidth(460)
        self.natal, self.chart = natal, chart
        self.jd: float | None = None
        self.label = ""
        self.kind = QComboBox()
        for text, key in RETURN_KINDS:
            self.kind.addItem(text, key)
        self.year = QSpinBox(minimum=1, maximum=3000)
        self.year.setValue(dt.date.today().year)
        self.place_edit = PlaceEdit(dict(name=natal.place, country=natal.country,
                                         lat=natal.lat, lon=natal.lon, tz_name=tz))
        self.dates = QListWidget()
        self.info = QLabel()
        self.info.setWordWrap(True)
        form = QFormLayout()
        form.addRow("Soggetto", QLabel(f"<b>{natal.name}</b>"))
        form.addRow("Tipo", self.kind)
        form.addRow("Anno", self.year)
        form.addRow("Residenza", self.place_edit)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText("Visualizza")
        self.bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        self.bb.accepted.connect(self.accept)
        self.bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(QLabel("Scegliere la rivoluzione:"))
        lay.addWidget(self.dates)
        lay.addWidget(self.info)
        lay.addWidget(self.bb)
        self.kind.currentIndexChanged.connect(self.refresh)
        self.year.valueChanged.connect(self.refresh)
        self.place_edit.placeChosen.connect(self.refresh)
        self.dates.itemDoubleClicked.connect(lambda _i: self.accept())
        self.refresh()

    @property
    def place(self) -> dict:
        return self.place_edit.place

    def refresh(self, *_args) -> None:
        key, year = self.kind.currentData(), self.year.value()
        lon = self.chart.point(key).lon
        if key == "sole" and not getattr(self.natal, "pair", None):
            jd = solar_return(lon, year, self.natal.month, self.natal.day)
            found = [jd] if jd else returns_in_year(key, lon, year)
        else:
            found = returns_in_year(key, lon, year)
        pl = self.place
        self.dates.clear()
        for jd in found:
            it = QListWidgetItem(format_jd(jd, pl["tz_name"], pl["lon"]))
            it.setData(Qt.UserRole, jd)
            self.dates.addItem(it)
        if found:
            self.dates.setCurrentRow(0)
        name = BODY_INFO[key][0]
        self.info.setText(
            f"{name} natale a {format_lon(lon)} · {tz_caption(pl['tz_name'])}"
            + ("" if found else f"<br><b>Nessun ritorno di {name} nel {year}.</b>")
            + ("<br>Più passaggi per la retrogradazione: scegliere quale usare."
               if key in ("mercurio", "venere", "marte") and len(found) > 1 else ""))
        self.bb.button(QDialogButtonBox.Ok).setEnabled(bool(found))

    def accept(self) -> None:
        it = self.dates.currentItem()
        if it is None:
            return
        self.jd = it.data(Qt.UserRole)
        self.label = f"{self.kind.currentText()} {self.year.value()}"
        super().accept()


# ---------------------------------------------------------------------------
class TransitDialog(QDialog):
    def __init__(self, tz: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tema di transito")
        self.when = QDateTimeEdit(QDateTime.currentDateTime())
        self.when.setDisplayFormat("dd/MM/yyyy HH:mm")
        self.when.setCalendarPopup(True)
        self.orb = QDoubleSpinBox(minimum=0.5, maximum=10, decimals=1, singleStep=0.5,
                                  suffix="°")
        self.orb.setValue(2.0)
        form = QFormLayout()
        form.addRow(f"Data e ora ({tz_caption(tz)})", self.when)
        form.addRow("Orbita dei transiti", self.orb)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Visualizza")
        bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(bb)

    def parts(self) -> tuple[int, int, int, int, int]:
        d, t = self.when.date(), self.when.time()
        return d.year(), d.month(), d.day(), t.hour(), t.minute()


# ---------------------------------------------------------------------------
class TransitSearchDialog(QDialog):
    """Previsione transiti: quando un pianeta raggiunge un punto."""

    def __init__(self, natal, chart: Chart, tz: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Previsione transiti — {natal.name}")
        self.resize(640, 560)
        self.natal, self.chart, self.tz = natal, chart, tz
        self.body = QComboBox()
        for key in BODY_ID:
            self.body.addItem(BODY_INFO[key][0], key)
        self.body.setCurrentIndex(5)
        self.aspect = QComboBox()
        for key, name, _abbr, ang, _m in MAJOR:
            self.aspect.addItem(f"{name} ({ang:g}°)", (key, ang))
        self.on_natal = QRadioButton("Su punto del tema")
        self.on_zodiac = QRadioButton("Su punto zodiacale")
        self.on_natal.setChecked(True)
        self.target = QComboBox()
        for key in ASPECT_POINT_KEYS:
            p = chart.point(key)
            self.target.addItem(f"{p.name}  {format_lon(p.lon)}", p.lon)
        self.sign = QComboBox()
        self.sign.addItems(SIGNS)
        self.deg = QSpinBox(minimum=0, maximum=29, suffix="°")
        self.min = QSpinBox(minimum=0, maximum=59, suffix="'")
        zrow = QHBoxLayout()
        for w in (self.deg, self.min, self.sign):
            zrow.addWidget(w)
        zrow.addStretch(1)
        self.start = QDateEdit(QDateTime.currentDateTime().date())
        self.start.setDisplayFormat("dd/MM/yyyy")
        self.start.setCalendarPopup(True)
        self.direction = QComboBox()
        self.direction.addItems(["In avanti", "A ritroso"])
        self.count = QSpinBox(minimum=1, maximum=50)
        self.count.setValue(8)
        self.orb = QDoubleSpinBox(minimum=0, maximum=10, decimals=1, singleStep=0.5,
                                  suffix="°")
        self.orb.setSpecialValueText("zero (solo data esatta)")
        go = QPushButton("Cerca")
        go.setDefault(True)
        go.clicked.connect(self.run)
        save = QPushButton("Salva…")
        save.clicked.connect(lambda: save_table(self, self.table, self.caption(),
                                                "Previsione transiti.txt"))
        form = QFormLayout()
        form.addRow("Pianeta transitante", self.body)
        form.addRow("Aspetto", self.aspect)
        form.addRow(self.on_natal, self.target)
        form.addRow(self.on_zodiac, zrow)
        form.addRow("Inizio ricerca", self.start)
        form.addRow("Direzione", self.direction)
        form.addRow("Numero di date", self.count)
        form.addRow("Orbita", self.orb)
        self.table = result_table(["Inizio", f"Esatto ({tz_caption(tz)})", "Fine"])
        row = QHBoxLayout()
        row.addWidget(go)
        row.addWidget(save)
        row.addStretch(1)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addLayout(row)
        lay.addWidget(self.table, 1)
        self.on_natal.toggled.connect(self.sync)
        self.sync()

    def sync(self) -> None:
        nat = self.on_natal.isChecked()
        self.target.setEnabled(nat)
        for w in (self.sign, self.deg, self.min):
            w.setEnabled(not nat)

    def target_lon(self) -> float:
        if self.on_natal.isChecked():
            return self.target.currentData()
        return self.sign.currentIndex() * 30 + self.deg.value() + self.min.value() / 60

    def caption(self) -> str:
        where = (self.target.currentText() if self.on_natal.isChecked()
                 else format_lon(self.target_lon()))
        return f"{self.body.currentText()} {self.aspect.currentText()} {where}"

    def run(self) -> None:
        _akey, ang = self.aspect.currentData()
        d = self.start.date()
        jd0 = local_to_jd(d.year(), d.month(), d.day(), 0, 0, self.tz, self.natal.lon)
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            hits = search_transits(self.body.currentData(),
                                   aspect_targets(self.target_lon(), ang), jd0,
                                   self.direction.currentIndex() == 0,
                                   self.count.value(), self.orb.value())
        finally:
            QGuiApplication.restoreOverrideCursor()
        lon = self.natal.lon
        set_rows(self.table, [[format_jd(h.jd_start, self.tz, lon, False),
                               format_jd(h.jd, self.tz, lon),
                               format_jd(h.jd_end, self.tz, lon, False)] for h in hits])


# ---------------------------------------------------------------------------
class TransitTableDialog(QDialog):
    """Tabulazione transiti: tutti i transiti dell'anno sul tema radicale."""

    def __init__(self, natal, chart: Chart, tz: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Tabulazione transiti — {natal.name}")
        self.resize(760, 640)
        self.natal, self.chart, self.tz = natal, chart, tz
        self.year = QSpinBox(minimum=1, maximum=3000)
        self.year.setValue(dt.date.today().year)
        self.orb = QDoubleSpinBox(minimum=0.5, maximum=10, decimals=1, singleStep=0.5,
                                  suffix="°")
        self.orb.setValue(1.0)
        self.checks = {}
        brow = QHBoxLayout()
        for key in ("sole", "mercurio", "venere", "marte", "giove", "saturno", "urano",
                    "nettuno", "plutone"):
            cb = QCheckBox(BODY_INFO[key][0])
            cb.setChecked(key not in ("sole", "mercurio", "venere"))
            self.checks[key] = cb
            brow.addWidget(cb)
        brow.addStretch(1)
        go = QPushButton("Calcola")
        go.setDefault(True)
        go.clicked.connect(self.run)
        save = QPushButton("Salva…")
        save.clicked.connect(lambda: save_table(
            self, self.table, f"Transiti {self.year.value()} - {natal.name}",
            f"Transiti {self.year.value()} {natal.name.title()}.txt"))
        top = QHBoxLayout()
        top.addWidget(QLabel("Anno"))
        top.addWidget(self.year)
        top.addWidget(QLabel("  Orbita"))
        top.addWidget(self.orb)
        top.addWidget(go)
        top.addWidget(save)
        top.addStretch(1)
        self.table = result_table(["Inizio", f"Esatto ({tz_caption(tz)})", "Fine",
                                   "Transito", "", "Aspetto", "Radix"])
        self.status = QLabel("I transiti della Luna non sono calcolati (troppo rapidi).")
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addLayout(brow)
        lay.addWidget(self.table, 1)
        lay.addWidget(self.status)

    def run(self) -> None:
        bodies = [k for k, cb in self.checks.items() if cb.isChecked()]
        y = self.year.value()
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            hits = transits_in_period(self.chart, year_start(y), year_start(y + 1),
                                      bodies, self.orb.value())
        finally:
            QGuiApplication.restoreOverrideCursor()
        lon = self.natal.lon
        set_rows(self.table, [
            [format_jd(h.jd_start, self.tz, lon, False), format_jd(h.jd, self.tz, lon),
             format_jd(h.jd_end, self.tz, lon, False), h.tname, ASPECT_GLYPHS[h.akey],
             h.aname, h.nname] for h in hits], symbol_cols=(4,))
        self.status.setText(f"{len(hits)} transiti esatti nel {y}.")
