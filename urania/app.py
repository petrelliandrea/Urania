"""Finestra principale di Urania."""
from __future__ import annotations

import datetime as dt
import sys
from zoneinfo import ZoneInfo, available_timezones

from PySide6.QtCore import QRectF, QSettings, QStringListModel, Qt, QTimer, QUrl
from PySide6.QtGui import (QAction, QActionGroup, QColor, QDesktopServices, QFont, QFontDatabase,
                           QFontMetrics, QGuiApplication, QKeySequence, QPainter, QPalette,
                           QPen)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QCompleter, QDialog,
    QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QDockWidget, QSpinBox, QSplashScreen, QStackedWidget, QTabBar, QToolButton, QTableWidget, QTableWidgetItem,
    QTabWidget,
    QToolBar,
    QVBoxLayout, QWidget)

from . import __version__
from . import geo, themes, updates
from .astro import (ASPECT_GLYPHS, ASPECT_POINT_KEYS, ASPECTS, ASTEROID_KEYS,
                    HOUSE_SYSTEMS, ORBS_A, ORBS_STRETTE, ROMAN, compute_chart, default_calendar,
                    format_lon, julian_day, text_report)
from .astro import house_of
from .chart_widget import SYMBOL_FONTS, URANIA_FONT, ChartWidget, load_symbol_font
from .analysis import harmonic_chart
from .analysis_ui import (ArchiveSearchDialog, BiorhythmDialog, EphemerisDialog,
                          LunationsDialog, MidpointDialog, coordinates_dialog,
                          parts_dialog, stars_dialog)
from .couple import composite_hand, composite_spacetime, synastry_aspects
from .italy_time import utc_offset as italy_utc_offset
from .couple_ui import CoupleDialog
from .home import GUIDE, WelcomePage, backup_dir, daily_backup, install_error_handler
from .logo import app_icon, logo_pixmap, splash_pixmap
from .extras import composite_group
from .extras_ui import (AstroMapDialog, GraphiScopeDialog, GroupDialog, JonasDialog,
                        MonthCalendarDialog, RelocationDialog, TimeShiftDialog,
                        TransiMasterDialog, ayanamsa_dialog, strength_dialog)
from .final import harmonic, trutina
from .final_ui import (HarmonicDialog, LocalSpaceDialog, MoveSubjectsDialog,
                       QuickCompareDialog, TransAnalysisDialog, TransiScannerDialog,
                       TrutinaDialog)
from .directions import progressed_jd
from .directions_ui import DirectionsDialog, ProgressedDialog
from .predict import (aspect_targets, cross_aspects, crossings, format_jd, jd_to_local,
                      local_to_jd, orb_window, sdiff)
from .predict_ui import (ReturnsDialog, TransitDialog, TransitSearchDialog,
                         TransitTableDialog, tz_caption)
from .db import Database, Subject, default_db_path
from .explorer_import import archive_names, read_archive

CALENDARS = [("Gregoriano", "GR"), ("Giuliano", "GI")]


def auto_offset(tz_name: str, y: int, mo: int, d: int, h: int, mi: int) -> float | None:
    """Scostamento da UTC (ore) in vigore a quella data nel fuso indicato."""
    try:
        t = dt.datetime(y, mo, d, h, mi, tzinfo=ZoneInfo(tz_name))
        return t.utcoffset().total_seconds() / 3600.0
    except Exception:
        return None


class CoordEdit(QWidget):
    """Gradi, primi e emisfero."""

    def __init__(self, max_deg: int, pos: str, neg: str):
        super().__init__()
        self.deg = QSpinBox(minimum=0, maximum=max_deg, suffix="°")
        self.min = QSpinBox(minimum=0, maximum=59, suffix="'")
        self.hemi = QComboBox()
        self.hemi.addItems([pos, neg])
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        for w in (self.deg, self.min, self.hemi):
            lay.addWidget(w)
        lay.addStretch(1)

    def value(self) -> float:
        v = self.deg.value() + self.min.value() / 60.0
        return v if self.hemi.currentIndex() == 0 else -v

    def set_value(self, v: float) -> None:
        m = round(abs(v) * 60)
        self.deg.setValue(m // 60)
        self.min.setValue(m % 60)
        self.hemi.setCurrentIndex(0 if v >= 0 else 1)


class SubjectDialog(QDialog):
    def __init__(self, db: Database, subject: Subject, parent=None):
        super().__init__(parent)
        self.db, self.subject = db, subject
        self.setWindowTitle("Dati di nascita")
        self.setMinimumWidth(520)

        self.name = QLineEdit(subject.name)
        self.day = QSpinBox(minimum=1, maximum=31)
        self.month = QSpinBox(minimum=1, maximum=12)
        self.year = QSpinBox(minimum=1, maximum=3000)
        self.hour = QSpinBox(minimum=0, maximum=23)
        self.minute = QSpinBox(minimum=0, maximum=59)
        today = QPushButton("Adesso")
        today.clicked.connect(self.set_now)
        date_row = QHBoxLayout()
        for w, lab in ((self.day, "G"), (self.month, "M"), (self.year, "A")):
            date_row.addWidget(QLabel(lab))
            date_row.addWidget(w)
        date_row.addSpacing(12)
        date_row.addWidget(QLabel("ore"))
        date_row.addWidget(self.hour)
        date_row.addWidget(QLabel(":"))
        date_row.addWidget(self.minute)
        date_row.addWidget(today)
        date_row.addStretch(1)

        self.calendar = QComboBox()
        for label, code in CALENDARS:
            self.calendar.addItem(label, code)

        self.place = QLineEdit(subject.place)
        self.place.setPlaceholderText("Scrivi le prime lettere e scegli dall'elenco")
        # localita' gia' usate nei propri archivi + archivio GeoNames
        self._own = [dict(name=r["name"], country=r["country"], lat=r["lat"], lon=r["lon"],
                          tz_name=r["tz_name"], key=geo.fold(r["name"]),
                          label=f"{r['name']} — {r['country'] or '?'}  (archivio)")
                     for r in db.places()]
        self._places = {}
        self._place_model = QStringListModel(self)
        comp = QCompleter(self._place_model, self)
        comp.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        comp.setMaxVisibleItems(14)
        comp.activated.connect(self.place_chosen)
        self.place.setCompleter(comp)
        self.place.textEdited.connect(self.place_typed)
        self.country = QLineEdit(subject.country)
        self.lat = CoordEdit(90, "N", "S")
        self.lon = CoordEdit(180, "E", "W")

        self.tz = QComboBox(editable=True)
        self.tz.addItems(sorted(available_timezones()))
        self.tz.setInsertPolicy(QComboBox.NoInsert)
        self.tz.completer().setFilterMode(Qt.MatchContains)
        self.tz.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.auto = QCheckBox("Calcola fuso e ora legale automaticamente")
        self.offset = QDoubleSpinBox(minimum=-14, maximum=14, decimals=3, singleStep=0.5,
                                     suffix=" h")
        self.offset.setToolTip("Ore a EST di Greenwich in vigore alla nascita, ora legale "
                               "inclusa (Italia: +1 inverno, +2 estate)")
        lmt = QPushButton("Ora locale (LMT)")
        lmt.setToolTip("Usa il tempo medio locale ricavato dalla longitudine: "
                       "adatto alle date anteriori ai fusi orari")
        lmt.clicked.connect(self.use_lmt)
        off_row = QHBoxLayout()
        off_row.addWidget(self.offset)
        off_row.addWidget(lmt)
        off_row.addStretch(1)
        self.offset_note = QLabel()
        self.offset_note.setWordWrap(True)
        self.offset_note.setStyleSheet("color: #b45309;")

        self.activity = QLineEdit(subject.activity)
        self.classification = QLineEdit(subject.classification)
        self.notes = QPlainTextEdit(subject.notes)
        self.notes.setFixedHeight(80)
        self.archive = QComboBox()
        for aid, aname, _n in db.archives():
            self.archive.addItem(aname, aid)

        form = QFormLayout()
        form.addRow("Nome", self.name)
        form.addRow("Data e ora", date_row)
        self.date_note = QLabel()
        self.date_note.setStyleSheet("color: #d0342c; font-weight: 600;")
        form.addRow("", self.date_note)
        form.addRow("Calendario", self.calendar)
        form.addRow("Località", self.place)
        form.addRow("Stato", self.country)
        form.addRow("Latitudine", self.lat)
        form.addRow("Longitudine", self.lon)
        form.addRow("Fuso orario", self.tz)
        form.addRow("", self.auto)
        form.addRow("Scostamento da UTC", off_row)
        form.addRow("", self.offset_note)
        form.addRow("Attività", self.activity)
        form.addRow("Classificazione", self.classification)
        form.addRow("Annotazioni", self.notes)
        form.addRow("Archivio", self.archive)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("Registra")
        self.buttons.button(QDialogButtonBox.Cancel).setText("Annulla")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.buttons)

        # valori iniziali
        s = subject
        self.day.setValue(s.day); self.month.setValue(s.month); self.year.setValue(s.year)
        self.hour.setValue(s.hour); self.minute.setValue(s.minute)
        self.calendar.setCurrentIndex(0 if s.calendar.upper().startswith("GR") else 1)
        self.lat.set_value(s.lat); self.lon.set_value(s.lon)
        self.tz.setCurrentText(s.tz_name or "Europe/Rome")
        self.offset.setValue(s.utc_offset)
        self.auto.setChecked(bool(s.tz_name))
        i = self.archive.findData(s.archive_id)
        self.archive.setCurrentIndex(max(i, 0))

        for w in (self.day, self.month, self.year, self.hour, self.minute):
            w.valueChanged.connect(self.date_changed)
        self.tz.currentTextChanged.connect(self.refresh_offset)
        self.auto.toggled.connect(self.refresh_offset)
        self.name.textChanged.connect(self.validate)
        self.place.editingFinished.connect(self.refresh_offset)
        self.refresh_offset()
        self.validate()

    def date_is_valid(self) -> bool:
        y, m, d = self.year.value(), self.month.value(), self.day.value()
        days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
        julian = self.calendar.currentData() == "GI"
        if m == 2 and y % 4 == 0 and (julian or y % 100 != 0 or y % 400 == 0):
            days = 29
        return d <= days

    def validate(self) -> None:
        ok = self.date_is_valid()
        self.date_note.setText("" if ok else "Questa data non esiste: controlla giorno e mese.")
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(
            ok and bool(self.name.text().strip()))

    def set_now(self) -> None:
        now = dt.datetime.now()
        self.day.setValue(now.day); self.month.setValue(now.month); self.year.setValue(now.year)
        self.hour.setValue(now.hour); self.minute.setValue(now.minute)

    def date_changed(self) -> None:
        cal = default_calendar(self.year.value(), self.month.value(), self.day.value())
        self.calendar.setCurrentIndex(0 if cal == "GR" else 1)
        self.validate()
        if self.date_is_valid():
            self.refresh_offset()

    def refresh_offset(self) -> None:
        self.offset.setEnabled(not self.auto.isChecked())
        self.offset_note.setText("")
        if not self.auto.isChecked():
            return
        off, note = italy_utc_offset(
            self.tz.currentText(), self.place.text(), self.year.value(), self.month.value(),
            self.day.value(), self.hour.value(), self.minute.value())
        self.offset_note.setText(note)
        if off is not None:
            self.offset.setValue(off)

    def use_lmt(self) -> None:
        self.auto.setChecked(False)
        self.offset.setValue(self.lon.value() / 15.0)

    def place_typed(self, text: str) -> None:
        q = geo.fold(text)
        found = []
        if len(q) >= 2:
            found = geo.search(text, 40)
            found += [r for r in self._own if r["key"].startswith(q)][:15]
        self._places = {r["label"]: r for r in found}
        self._place_model.setStringList(list(self._places))
        if found:
            self.place.completer().complete()

    def place_chosen(self, text: str) -> None:
        r = self._places.get(text)
        if r is None:
            return
        # il completamento scrive l'etichetta intera nella casella subito dopo
        # questo segnale: il nome pulito va quindi impostato al giro successivo
        QTimer.singleShot(0, lambda: (self.place.setText(r["name"]), self.refresh_offset()))
        if r["tz_name"]:
            self.auto.setChecked(True)
        self.country.setText(r["country"])
        self.lat.set_value(r["lat"])
        self.lon.set_value(r["lon"])
        if r["tz_name"]:
            self.tz.setCurrentText(r["tz_name"])

    def accept(self) -> None:
        s = self.subject
        s.name = self.name.text().strip()
        s.day, s.month, s.year = self.day.value(), self.month.value(), self.year.value()
        s.hour, s.minute = self.hour.value(), self.minute.value()
        s.calendar = self.calendar.currentData()
        s.place, s.country = self.place.text().strip(), self.country.text().strip()
        s.lat, s.lon = self.lat.value(), self.lon.value()
        s.tz_name = self.tz.currentText() if self.auto.isChecked() else ""
        s.utc_offset = self.offset.value()
        s.activity = self.activity.text().strip()
        s.classification = self.classification.text().strip()
        s.notes = self.notes.toPlainText().strip()
        s.archive_id = self.archive.currentData()
        super().accept()


class ImportDialog(QDialog):
    def __init__(self, folder: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Importa archivi di Explorer")
        self.folder = folder
        self.list = QListWidget()
        for name in archive_names(folder):
            recs, warns = read_archive(folder, name)
            if not recs:
                continue
            it = QListWidgetItem(f"{name}  -  {len(recs)} soggetti")
            it.setData(Qt.UserRole, name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked)
            self.list.addItem(it)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Importa")
        bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(f"Archivi trovati in:\n{folder}"))
        lay.addWidget(self.list)
        lay.addWidget(QLabel("I soggetti già presenti (stesso nome e data) vengono saltati."))
        lay.addWidget(bb)

    def selected(self) -> list[str]:
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())
                if self.list.item(i).checkState() == Qt.Checked]


class OrbsDialog(QDialog):
    """Variazione Orbite Aspetti: set A fisso, set B e C modificabili."""

    def __init__(self, sets: dict[str, list[float]], active: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Variazione orbite aspetti")
        self.adopted: str | None = None
        grid = QGridLayout()
        for c, text in enumerate(["Aspetto", "Angolo", "A", "B", "C"]):
            lab = QLabel(f"<b>{text}</b>")
            lab.setAlignment(Qt.AlignCenter if c else Qt.AlignLeft)
            grid.addWidget(lab, 0, c)
        self.spins: dict[str, list[QDoubleSpinBox]] = {"B": [], "C": []}
        for r, (_key, name, _abbr, ang, major) in enumerate(ASPECTS, start=1):
            grid.addWidget(QLabel(f"<b>{name}</b>" if major else name), r, 0)
            a = QLabel(f"{ang:.1f}°".replace(".0°", "°"))
            a.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(a, r, 1)
            fixed = QLabel(f"{sets['A'][r - 1]:g}°")
            fixed.setAlignment(Qt.AlignCenter)
            grid.addWidget(fixed, r, 2)
            for c, name_set in enumerate(("B", "C"), start=3):
                sp = QDoubleSpinBox(minimum=0, maximum=15, decimals=1, singleStep=0.5,
                                    suffix="°")
                sp.setValue(sets[name_set][r - 1])
                self.spins[name_set].append(sp)
                grid.addWidget(sp, r, c)
        grid.setHorizontalSpacing(18)
        row = QHBoxLayout()
        for name_set in ("A", "B", "C"):
            b = QPushButton(f"Adotta {name_set}")
            b.setDefault(name_set == active)
            b.clicked.connect(lambda _=False, n=name_set: self.adopt(n))
            row.addWidget(b)
        cancel = QPushButton("Annulla")
        cancel.clicked.connect(self.reject)
        row.addStretch(1)
        row.addWidget(cancel)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            f"Set in uso: <b>{active}</b>. Il set A non è modificabile. Gli aspetti non in "
            "grassetto sono i minori, usati solo con \"Aspetti minori\" attivo. "
            "Decile, Novile e Settile non vengono riportati nei temi."))
        lay.addLayout(grid)
        lay.addLayout(row)

    def adopt(self, name: str) -> None:
        self.adopted = name
        self.accept()

    def values(self, name: str) -> list[float]:
        return [sp.value() for sp in self.spins[name]]


class PlacesDialog(QDialog):
    """Località personali: quelle salvate con i propri soggetti o aggiunte a mano."""

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Località personali")
        self.resize(560, 620)
        self.db = db
        self.list = QListWidget()
        self.name = QLineEdit(placeholderText="Nome, es. Collettara (AQ)")
        self.country = QLineEdit("Italia")
        self.lat = CoordEdit(90, "N", "S")
        self.lon = CoordEdit(180, "E", "W")
        self.tz = QComboBox(editable=True)
        self.tz.addItems(sorted(available_timezones()))
        self.tz.setCurrentText("Europe/Rome")
        add = QPushButton("Aggiungi")
        add.clicked.connect(self.add)
        rem = QPushButton("Elimina la località selezionata")
        rem.clicked.connect(self.remove)
        form = QFormLayout()
        form.addRow("Nome", self.name)
        form.addRow("Stato", self.country)
        form.addRow("Latitudine", self.lat)
        form.addRow("Longitudine", self.lon)
        form.addRow("Fuso orario", self.tz)
        form.addRow("", add)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Queste località compaiono nella ricerca insieme all'archivio "
                             "generale, marcate \"(archivio)\"."))
        lay.addWidget(self.list, 1)
        lay.addWidget(rem)
        lay.addLayout(form)
        self.reload()

    def reload(self) -> None:
        self.list.clear()
        for r in self.db.places():
            it = QListWidgetItem(f"{r['name']} — {r['country']}   "
                                 f"({r['lat']:.3f}°, {r['lon']:.3f}°)  {r['tz_name']}")
            it.setData(Qt.UserRole, r["id"])
            self.list.addItem(it)

    def add(self) -> None:
        if self.name.text().strip():
            self.db.add_place(self.name.text().strip(), self.country.text().strip(),
                              self.lat.value(), self.lon.value(), self.tz.currentText())
            self.name.clear()
            self.reload()

    def remove(self) -> None:
        it = self.list.currentItem()
        if it is not None:
            self.db.delete_place(it.data(Qt.UserRole))
            self.reload()


def veil_color(widget: QWidget) -> QColor:
    """Velo leggero sullo sfondo delle tabelle (caselle non usate di una griglia):
    lo sfondo spostato di poco verso il colore del testo, in qualsiasi tema."""
    pal = widget.palette()
    bg, fg = pal.color(QPalette.Base), pal.color(QPalette.Text)
    mix = lambda a, b: round(a + (b - a) * 0.14)
    return QColor(mix(bg.red(), fg.red()), mix(bg.green(), fg.green()), mix(bg.blue(), fg.blue()))


def edge_color(widget: QWidget, strength: float = 0.30) -> QColor:
    """Colore dei bordi interni: lo sfondo della finestra spostato verso il colore
    del testo. Calcolato dalla tavolozza, vale per il tema chiaro e per lo scuro."""
    if themes.current is not None and strength >= 0.3:
        return QColor(themes.current["edge"])
    pal = widget.palette()
    bg, fg = pal.color(QPalette.Window), pal.color(QPalette.WindowText)
    mix = lambda a, b: round(a + (b - a) * strength)
    return QColor(mix(bg.red(), fg.red()), mix(bg.green(), fg.green()), mix(bg.blue(), fg.blue()))


class Framed(QWidget):
    """Contenitore che disegna il bordo attorno al proprio contenuto. Con un tema
    grafico diventa un cartoncino: angoli arrotondati, bordo del tema, eventuale
    ombra piena sfalsata e doppio filetto."""

    def __init__(self, inner: QWidget):
        super().__init__()
        self._lay = QVBoxLayout(self)
        self._lay.addWidget(inner)
        self.restyle()

    def restyle(self) -> None:
        t = themes.current
        if t is None:
            self._lay.setContentsMargins(1, 1, 1, 1)
        else:
            m = max(2, t["radius"] // 2) + t["edge_w"] + (5 if t["double"] else 0)
            self._lay.setContentsMargins(m, m, m + t["lift"], m + t["lift"])
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        t = themes.current
        if t is None:
            p.setPen(QPen(edge_color(self), 1))
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))
            p.end()
            return
        p.setRenderHint(QPainter.Antialiasing, True)
        w = t["edge_w"]
        card = QRectF(self.rect()).adjusted(w / 2 + 0.5, w / 2 + 0.5,
                                            -t["lift"] - w / 2 - 0.5, -t["lift"] - w / 2 - 0.5)
        if t["shade"]:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["shade"]))
            p.drawRoundedRect(card.translated(t["lift"], t["lift"]), t["radius"], t["radius"])
        p.setBrush(QColor(t["card"]))
        p.setPen(QPen(QColor(t["edge"]), w) if w else Qt.NoPen)
        p.drawRoundedRect(card, t["radius"], t["radius"])
        if t["double"]:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(t["edge"]), 0.8))
            p.drawRoundedRect(card.adjusted(4, 4, -4, -4), t["radius"], t["radius"])
        p.end()


class LinedToolBar(QToolBar):
    """Barra degli strumenti con una linea di separazione sul bordo inferiore."""

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        p = QPainter(self)
        p.setPen(QPen(edge_color(self), 1))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        p.end()


class DockTitle(QWidget):
    """Barra del titolo dei pannelli. I due pulsanti sono caratteri di testo e
    non icone del sistema: prendono cosi' il colore del tema chiaro o scuro."""

    def paintEvent(self, _e) -> None:
        p = QPainter(self)                      # fascia leggermente piu' marcata e bordo
        t = themes.current
        if t is None:
            p.fillRect(self.rect(), edge_color(self, 0.10))
            p.setPen(QPen(edge_color(self), 1))
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        else:                                   # stessa curvatura dei pannelli del tema
            p.setRenderHint(QPainter.Antialiasing, True)
            w = max(1, t["edge_w"])
            r = QRectF(self.rect()).adjusted(w / 2 + 0.5, w / 2 + 0.5, -w / 2 - 0.5, -w / 2 - 0.5)
            p.setBrush(QColor(t["tab_off"]))
            p.setPen(QPen(QColor(t["edge"]), w) if t["edge_w"] else Qt.NoPen)
            radius = min(t["radius"], r.height() / 2)
            p.drawRoundedRect(r, radius, radius)
        p.end()

    def __init__(self, dock: QDockWidget):
        super().__init__(dock)
        label = QLabel(dock.windowTitle())
        f = label.font()
        f.setBold(True)
        label.setFont(f)
        sym = QFont()
        sym.setFamilies(SYMBOL_FONTS)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 2, 2, 2)
        lay.setSpacing(0)
        lay.addWidget(label, 1)
        for text, tip, slot in (
                ("❐", "Stacca il pannello in una finestra, o riaggancialo",
                 lambda: dock.setFloating(not dock.isFloating())),
                ("✕", "Chiudi il pannello (si riapre dal menu Visualizza)", dock.close)):
            b = QToolButton()
            b.setText(text)
            b.setFont(sym)
            b.setAutoRaise(True)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(slot)
            lay.addWidget(b)


def make_table(headers: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


def fill_table(table: QTableWidget, rows: list[list[str]], symbol_cols=(),
               right_cols=(), headers: list[str] | None = None) -> None:
    if headers:
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
    table.setRowCount(len(rows))
    sym = QFont()
    sym.setFamilies(SYMBOL_FONTS)
    sym.setPointSize(table.font().pointSize() + 3)
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            it = QTableWidgetItem(text)
            if c in symbol_cols:
                it.setFont(sym)
                it.setTextAlignment(Qt.AlignCenter)
            elif c in right_cols:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            table.setItem(r, c, it)


class MainWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        load_symbol_font()
        self.db = db
        self.settings = QSettings("Urania", "Urania")
        self.current: Subject | None = None
        self.natal: Subject | None = None      # ultimo soggetto richiamato dall'archivio
        self.overlay: dict | None = None       # tema di transito sovrapposto
        self.chart = None
        self.setWindowTitle("Urania")
        self.resize(1320, 840)

        # --- pannello archivio ---
        self.archive_box = QComboBox()
        self.search = QLineEdit(placeholderText="Cerca nome…", clearButtonEnabled=True)
        self.subject_list = QListWidget()
        self.count_label = QLabel()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(8, 8, 4, 8)
        ll.addWidget(QLabel("Archivio"))
        ll.addWidget(self.archive_box)
        ll.addWidget(self.search)
        ll.addWidget(self.subject_list, 1)
        ll.addWidget(self.count_label)
        row = QHBoxLayout()
        for text, slot in (("Nuovo", self.new_subject), ("Modifica", self.edit_subject),
                           ("Elimina", self.delete_subject)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            row.addWidget(b)
        ll.addLayout(row)

        # --- grafico e tabelle ---
        self.chart_widget = ChartWidget()
        self.t_points = make_table(["", "Punto", "Posizione", "Longitudine", "Latitudine",
                                    "Moto/giorno", "Casa", "Moto"])
        self.t_houses = make_table(["Casa", "Cuspide", "Longitudine", "Ampiezza"])
        self.t_aspects = make_table(["Punto", "", "Aspetto", "Punto", "Distanza", "Scarto",
                                     "Orbita ammessa", "Fase"])
        self.t_grid = QTableWidget()
        self.t_grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t_grid.setSelectionMode(QAbstractItemView.NoSelection)
        self.report = QPlainTextEdit(readOnly=True)
        self.report.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.report.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.info = QPlainTextEdit(readOnly=True)
        # Il grafico sta al centro; archivio e tabelle sono pannelli agganciabili:
        # si possono staccare (finestre separate), spostare, impilare o chiudere.
        self.welcome = WelcomePage()
        self.welcome.action.connect(self.welcome_action)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.welcome)
        self.stack.addWidget(self.chart_widget)
        centre = Framed(self.stack)
        centre.setMinimumWidth(320)      # il centro puo' restringersi: lo decide chi usa il programma
        self.stack.setMinimumWidth(300)
        self.setCentralWidget(centre)
        self.setDockOptions(QMainWindow.AllowTabbedDocks | QMainWindow.AllowNestedDocks
                            | QMainWindow.AnimatedDocks)
        self.setTabPosition(Qt.AllDockWidgetAreas, QTabWidget.North)
        self.docks: list[QDockWidget] = []

        def dock(title: str, widget: QWidget, area) -> QDockWidget:
            d = QDockWidget(title, self)
            d.setObjectName("dock_" + title.lower())
            d.setWidget(Framed(widget))
            d.setFeatures(QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable
                          | QDockWidget.DockWidgetClosable)
            d.setTitleBarWidget(DockTitle(d))
            self.addDockWidget(area, d)
            self.docks.append(d)
            return d

        dock("Archivio", left, Qt.LeftDockWidgetArea)
        pages = [dock(title, w, Qt.RightDockWidgetArea) for title, w in (
            ("Posizioni", self.t_points), ("Case", self.t_houses),
            ("Aspetti", self.t_aspects), ("Griglia", self.t_grid),
            ("Tabulato", self.report), ("Dati", self.info))]
        for d in pages[1:]:
            self.tabifyDockWidget(pages[0], d)
        pages[0].raise_()
        self.resizeDocks([self.docks[0], pages[0]], [250, 430], Qt.Horizontal)

        # --- barra opzioni ---
        # barra delle azioni principali: pulsanti con scritte grandi
        ab = LinedToolBar("Azioni")
        ab.setObjectName("barra_azioni")
        ab.setMovable(False)
        self.action_bar = ab
        self.addToolBar(ab)
        # I pulsanti stanno in un contenitore con un proprio allineamento: messi
        # direttamente nella barra restavano schiacciati in alto, con il vuoto sotto.
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(6, 1, 6, 1)
        row.setSpacing(6)
        self.action_buttons = []
        for text, tip, slot in (
                ("Nuovo soggetto", "Inserisci i dati di nascita di una persona", self.new_subject),
                ("Tema di adesso", "Il cielo di questo momento", self.chart_of_now),
                ("Coppia", "Tema comparato o integrato con un'altra persona", self.do_couple),
                ("Rivoluzione", "Rivoluzione solare, lunare o planetaria", self.do_return),
                ("Transiti", "I transiti di una data sul tema di nascita", self.do_transit),
                ("Salva PDF", "Salva il foglio del tema in un file PDF", self.export_pdf),
                ("Stampa", "Stampa il foglio del tema", self.print_sheet),
                ("Guida", "Come si usa il programma", self.show_guide)):
            b = QToolButton()
            b.setText(text)
            b.setToolTip(tip)
            # categoria del pulsante: i temi grafici la usano per il colore
            b.setProperty("azione", "01111223"[len(self.action_buttons)])
            b.setAutoRaise(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(slot)
            row.addWidget(b, 0, Qt.AlignVCenter)
            self.action_buttons.append(b)
        row.addStretch(1)
        ab.addWidget(holder)
        self.addToolBarBreak()
        tb = LinedToolBar("Opzioni")
        tb.setObjectName("barra_opzioni")
        tb.setMovable(False)
        self.addToolBar(tb)
        self.house_box = QComboBox()
        self.house_box.addItems(list(HOUSE_SYSTEMS))
        self.node_box = QComboBox()
        self.node_box.addItems(["Nodo medio", "Nodo vero"])
        self.orb_box = QComboBox()
        self.orb_box.addItems(["A", "B", "C"])
        self.orb_box.setToolTip("Set di orbite degli aspetti (menu Personalizzazione)")
        self.minor_box = QCheckBox("Aspetti minori")
        self.chiron_box = QCheckBox("Chirone, X e Y")
        self.chiron_box.setToolTip("Chirone e i pianeti X e Y di Lisa Morpurgo")
        self.aster_box = QCheckBox("Asteroidi")
        self.aster_box.setToolTip("Cerere, Pallade, Giunone, Vesta")
        tb.addWidget(QLabel(" Domificazione "))
        tb.addWidget(self.house_box)
        tb.addWidget(QLabel("  Nodo "))
        tb.addWidget(self.node_box)
        tb.addWidget(QLabel("  Orbite "))
        tb.addWidget(self.orb_box)
        tb.addWidget(QLabel("  "))
        tb.addWidget(self.minor_box)
        tb.addWidget(QLabel("  "))
        tb.addWidget(self.chiron_box)
        tb.addWidget(QLabel("  "))
        tb.addWidget(self.aster_box)
        self.aspect_box = QComboBox()
        for key, text in (("pianeti", "Tra pianeti"), ("tutti", "Anche asteroidi"),
                          ("maggiori", "Solo maggiori"), ("nessuno", "Nessuna")):
            self.aspect_box.addItem(text, key)
        self.aspect_box.setToolTip("Quali aspetti tracciare come linee dentro il grafico.\n"
                                   "Solo maggiori: tra pianeti, Nodo, Chirone, X e Y.\n"
                                   "Tabelle e griglia li riportano sempre tutti.")
        tb.addWidget(QLabel("  Linee degli aspetti "))
        tb.addWidget(self.aspect_box)

        self.house_box.setCurrentText(self.settings.value("house", "Placido"))
        self.node_box.setCurrentIndex(int(self.settings.value("node", 0)))
        self.orb_box.setCurrentIndex(int(self.settings.value("orbs", 0)))
        # l'originale riporta sempre in griglia gli aspetti minori principali: dalla
        # versione 0.9.1 la casella parte attiva, anche per chi l'aveva gia' installato
        if self.settings.value("allineamento") != "1":
            self.settings.setValue("minor", "true")
            self.settings.setValue("allineamento", "1")
        self.minor_box.setChecked(self.settings.value("minor", "true") == "true")
        self.aster_box.setChecked(self.settings.value("asteroids", "false") == "true")
        # fino alla 0.9.8 era una spunta sola: chi l'aveva attiva ritrova attive tutte e due
        self.chiron_box.setChecked(self.settings.value(
            "chiron_xy", self.settings.value("asteroids", "false")) == "true")
        # chi aveva tolto le linee dal vecchio menu Visualizza > Grafico le ritrova tolte
        old = "nessuno" if self.settings.value("chart_aspects") == "false" else "pianeti"
        self.aspect_box.setCurrentIndex(max(0, self.aspect_box.findData(
            self.settings.value("chart_aspect_set", old))))

        self.build_menus()
        self.aspect_box.currentIndexChanged.connect(self.apply_chart_opts)
        self._default_state = self.saveState()
        # la prima volta (e dopo "Ripristina disposizione") il pannello di destra si
        # apre largo quanto la griglia degli aspetti; poi vale la larghezza scelta a mano
        self._fit_pending = self.settings.value("pannello_griglia") is None
        if self.settings.value("geometry") is not None:
            self.restoreGeometry(self.settings.value("geometry"))
            self.restoreState(self.settings.value("state"))
        # aspetto "di fabbrica", per poterci tornare dopo un tema grafico
        self._base_pt = QApplication.font().pointSizeF()
        self._base_family = QApplication.font().family()
        self._base_style = QApplication.style().objectName()
        self._text_size = self.settings.value("text_size", "normale")
        self.apply_theme(self.settings.value("theme", "system"))
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.refresh_colors)

        self.archive_box.currentIndexChanged.connect(self.reload_subjects)
        self.search.textChanged.connect(self.reload_subjects)
        self.subject_list.currentItemChanged.connect(self.subject_selected)
        self.subject_list.itemDoubleClicked.connect(lambda _i: self.edit_subject())
        for w in (self.house_box, self.node_box, self.orb_box):
            w.currentIndexChanged.connect(self.recompute)
        self.minor_box.toggled.connect(self.recompute)
        self.aster_box.toggled.connect(self.recompute)
        self.chiron_box.toggled.connect(self.recompute)

        self.reload_archives()

    # ------------------------------------------------------------------
    def build_menus(self) -> None:
        bar = self.menuBar()
        order = ["&File", "&Soggetto", "A&nalisi", "&Coppia", "Pre&visioni", "&Visualizza",
                 "&Personalizzazione", "&Aiuto"]
        made = {t: bar.addMenu(t) for t in order}

        class mb:                       # i menu esistono gia', nell'ordine voluto
            addMenu = staticmethod(lambda t: made[t])
        m = mb.addMenu("&File")
        self.add_action(m, "Nuovo archivio…", self.new_archive)
        self.add_action(m, "Elimina archivio…", self.delete_archive)
        m.addSeparator()
        self.add_action(m, "Importa archivi di Explorer…", self.import_explorer, "Ctrl+I")
        m.addSeparator()
        self.add_action(m, "Ricerca negli archivi…", self.do_archive_search, "Ctrl+F")
        self.add_action(m, "Copia il soggetto in un altro archivio…", self.copy_subject)
        self.add_action(m, "Fondi questo archivio in un altro…", self.merge_archive)
        self.add_action(m, "Sposta o copia più soggetti…", self.move_subjects)
        m.addSeparator()
        self.add_action(m, "Esporta foglio in PDF…", self.export_pdf, "Ctrl+E")
        self.add_action(m, "Esporta foglio in PNG…", self.export_png)
        self.add_action(m, "Salva tabulato…", self.export_text)
        self.add_action(m, "Stampa foglio…", self.print_sheet, "Ctrl+Shift+P")
        m.addSeparator()
        self.add_action(m, "Salva una copia di sicurezza…", self.save_backup)
        self.add_action(m, "Ripristina una copia di sicurezza…", self.restore_backup)
        m.addSeparator()
        self.add_action(m, "Esporta elenco dell'archivio…", self.export_archive_list)
        self.add_action(m, "Località personali…", lambda: PlacesDialog(self.db, self).exec())
        m.addSeparator()
        self.add_action(m, "Esci", self.close, QKeySequence.Quit)
        m = mb.addMenu("&Soggetto")
        self.add_action(m, "Nuovo…", self.new_subject, QKeySequence.New)
        self.add_action(m, "Modifica…", self.edit_subject)
        self.add_action(m, "Elimina", self.delete_subject)
        m.addSeparator()
        self.add_action(m, "Tema del momento", self.chart_of_now, "Ctrl+T")
        m = mb.addMenu("&Visualizza")
        tm = m.addMenu("Tema")
        self.theme_actions = {}
        group = QActionGroup(self)
        for key, text in themes.MENU:
            if key == "carta":
                tm.addSeparator()
            a = QAction(text, self, checkable=True)
            a.triggered.connect(lambda _=False, k=key: self.apply_theme(k))
            group.addAction(a)
            tm.addAction(a)
            self.theme_actions[key] = a
        m.addSeparator()
        for d in self.docks:
            m.addAction(d.toggleViewAction())
        m.addSeparator()
        sm = m.addMenu("Dimensione del testo")
        self.size_actions = {}
        sgroup = QActionGroup(self)
        for key, text in (("normale", "Normale"), ("grande", "Grande"), ("molto", "Molto grande")):
            a = QAction(text, self, checkable=True)
            a.triggered.connect(lambda _=False, k=key: self.apply_text_size(k))
            sgroup.addAction(a)
            sm.addAction(a)
            self.size_actions[key] = a
        gm = m.addMenu("Grafico")
        self.chart_opts = {}
        for key, text, default in (("angle_aspects", "Aspetti con Ascendente e Medio Cielo", False),
                                   ("degrees", "Gradi dei pianeti", True)):
            a = QAction(text, self, checkable=True)
            a.setChecked(self.settings.value("chart_" + key, "true" if default else "false") == "true")
            a.toggled.connect(self.apply_chart_opts)
            gm.addAction(a)
            self.chart_opts[key] = a
        gm.addSeparator()
        self.add_action(gm, "Ingrandisci", lambda: self.chart_widget.zoom_in(), "Ctrl++")
        self.add_action(gm, "Riduci", lambda: self.chart_widget.zoom_out(), "Ctrl+-")
        self.add_action(gm, "Grafico intero", lambda: self.chart_widget.zoom_reset(), "Ctrl+0")
        self.apply_chart_opts()
        m.addSeparator()
        self.add_action(m, "Stacca tutti i pannelli", lambda: self.float_pages(True))
        self.add_action(m, "Riaggancia tutti i pannelli", lambda: self.float_pages(False))
        self.add_action(m, "Ripristina disposizione", self.reset_layout)
        m = mb.addMenu("A&nalisi")
        self.add_action(m, "Stelle fisse…", lambda: self.analysis(stars_dialog))
        self.add_action(m, "Parti arabe…", lambda: self.analysis(parts_dialog))
        self.add_action(m, "Midpoint e distanze zodiacali…", lambda: self.analysis(MidpointDialog))
        self.add_action(m, "Coordinate planetarie…", lambda: self.analysis(coordinates_dialog))
        m.addSeparator()
        self.add_action(m, "Tema di armonica…", self.do_harmonic, "Ctrl+H")
        self.add_action(m, "Bioritmi…", self.do_biorhythm)
        m.addSeparator()
        self.add_action(m, "Forza dei pianeti e modello planetario…",
                        lambda: self.analysis(strength_dialog))
        self.add_action(m, "Ayanamsa (zodiaco siderale)…", lambda: self.analysis(ayanamsa_dialog))
        self.add_action(m, "Arco Sole-Luna (metodo Jonas)…", self.do_jonas)
        m.addSeparator()
        self.add_action(m, "Rilocazione…", self.do_relocation)
        self.add_action(m, "Variazione ora evento…", self.do_time_shift)
        self.add_action(m, "Astrocartografia…", self.do_astromap)
        self.add_action(m, "Spazio Locale…", self.do_local_space)
        self.add_action(m, "Trutina di Hermes…", self.do_trutina)
        m = mb.addMenu("&Coppia")
        self.add_action(m, "Tema comparato o integrato…", self.do_couple, "Ctrl+K")
        self.add_action(m, "Chiudi tema comparato", self.close_transit)
        m.addSeparator()
        self.add_action(m, "Comparazione Veloce…", self.do_quick_compare)
        self.add_action(m, "Tema integrato di gruppo…", self.do_group)
        m = mb.addMenu("Pre&visioni")
        self.add_action(m, "Rivoluzione solare, lunare, planetaria…", self.do_return, "Ctrl+R")
        m.addSeparator()
        self.add_action(m, "Tema di transito…", self.do_transit, "Ctrl+Shift+T")
        self.add_action(m, "Chiudi tema di transito", self.close_transit)
        m.addSeparator()
        self.add_action(m, "Previsione transiti…", self.do_search)
        self.add_action(m, "Tabulazione transiti dell'anno…", self.do_table)
        self.add_action(m, "Ricerca estesa dei transiti (Transi-Master)…",
                        lambda: self.transit_tool(TransiMasterDialog))
        self.add_action(m, "Calendario mensile dei transiti…",
                        lambda: self.transit_tool(MonthCalendarDialog))
        self.add_action(m, "Effemeridi grafiche (Graphi-Scope)…", self.do_graphiscope)
        self.add_action(m, "Transi-Scanner…", lambda: self.transit_tool(TransiScannerDialog))
        self.add_action(m, "Trans-Analysis…", lambda: self.transit_tool(TransAnalysisDialog))
        m.addSeparator()
        self.add_action(m, "Lunazioni, eclissi e Tema della Luna Nuova…", self.do_lunations)
        self.add_action(m, "Calcolo effemeridi…", lambda: EphemerisDialog(self).exec())
        m.addSeparator()
        self.add_action(m, "Tema Progresso…", self.do_progressed, "Ctrl+P")
        self.add_action(m, "Direzioni primarie, secondarie, simboliche…",
                        self.do_directions, "Ctrl+D")
        m = mb.addMenu("&Personalizzazione")
        self.add_action(m, "Variazione orbite aspetti…", self.edit_orbs, "Ctrl+O")
        m = mb.addMenu("&Aiuto")
        self.add_action(m, "Guida rapida", self.show_guide, "F1")
        m.addSeparator()
        self.add_action(m, "Controlla aggiornamenti…", lambda: self.check_updates(manual=True))
        a = QAction("Controlla gli aggiornamenti all'avvio", self, checkable=True)
        a.setChecked(self.settings.value("updates", "true") == "true")
        a.toggled.connect(lambda on: self.settings.setValue("updates", "true" if on else "false"))
        m.addAction(a)
        m.addSeparator()
        self.add_action(m, "Informazioni su Urania", self.about)

    def add_action(self, menu, text, slot, shortcut=None) -> QAction:
        a = QAction(text, self)
        a.triggered.connect(slot)
        if shortcut:
            a.setShortcut(shortcut)
        menu.addAction(a)
        return a

    # --- aspetto e pannelli ----------------------------------------------
    def apply_text_size(self, key: str) -> None:
        scale = {"normale": 1.0, "grande": 1.2, "molto": 1.45}.get(key)
        if scale is None:
            key, scale = "normale", 1.0
        self._text_size = key
        t = themes.current
        f = QFont(QApplication.font())
        # in coda il carattere dei simboli propri: cosi' si vedono anche nei testi normali
        f.setFamilies([(t and t["family"]) or self._base_family, URANIA_FONT])
        f.setPointSizeF(self._base_pt * scale * (t["scale"] if t else 1.0))
        QApplication.setFont(f)
        for w in QApplication.allWidgets():      # anche le finestre gia' aperte
            w.setFont(f)
        mono = QFontDatabase.systemFont(QFontDatabase.FixedFont)
        mono.setPointSizeF(f.pointSizeF())
        self.report.setFont(mono)
        big = QFont(f)
        big.setPointSizeF(f.pointSizeF() * 1.2)
        bold = QFont(big)
        bold.setBold(True)                       # nei temi grafici i pulsanti sono in grassetto
        for b in self.action_buttons:
            b.setFont(big)
            b.setFixedHeight(b.fontMetrics().height() + 8)   # spazio uguale sopra e sotto
            b.setMinimumWidth(QFontMetrics(bold).horizontalAdvance(b.text()) + 30
                              if themes.current else 0)
        QTimer.singleShot(0, self.tune_tabs)
        self.welcome.apply_fonts(f.pointSizeF())
        self.settings.setValue("text_size", key)
        self.size_actions[key].setChecked(True)

    def tune_tabs(self) -> None:
        """Le linguette dei pannelli non abbreviano i nomi: se non ci stanno, scorrono."""
        for bar in self.findChildren(QTabBar):
            bar.setElideMode(Qt.ElideNone)
            bar.setUsesScrollButtons(True)
            bar.setExpanding(False)

    def welcome_action(self, key: str) -> None:
        {"new": self.new_subject, "now": self.chart_of_now, "import": self.import_explorer,
         "guide": self.show_guide}[key]()

    def show_guide(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Guida rapida")
        box.setIconPixmap(logo_pixmap(72))
        box.setTextFormat(Qt.RichText)
        box.setText(GUIDE)
        box.exec()

    def save_backup(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Salva una copia di sicurezza",
            f"Urania copia {dt.date.today():%Y-%m-%d}.db", "Archivio Urania (*.db)")
        if path:
            self.db.con.commit()
            import shutil
            shutil.copy2(self.db.path, path)
            QMessageBox.information(self, "Copia di sicurezza",
                                    f"Copia salvata in:\n{path}")

    def restore_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Ripristina una copia di sicurezza", str(backup_dir(self.db.path)),
            "Archivio Urania (*.db)")
        if not path:
            return
        if QMessageBox.question(
                self, "Ripristina una copia di sicurezza",
                "Tutti gli archivi attuali verranno sostituiti con quelli della copia scelta.\n"
                "Prima di farlo viene salvata una copia dello stato attuale.\n\nProcedere?"
        ) != QMessageBox.Yes:
            return
        import shutil
        self.db.con.commit()
        before = backup_dir(self.db.path) / f"prima del ripristino {dt.datetime.now():%Y-%m-%d %H%M%S}.db"
        shutil.copy2(self.db.path, before)
        self.db.con.close()
        shutil.copy2(path, self.db.path)
        self.db.reopen()
        self.natal = None
        self.show_subject(None)
        self.reload_archives()
        QMessageBox.information(self, "Ripristino completato",
                                "Gli archivi sono stati ripristinati.")

    def apply_theme(self, key: str) -> None:
        """Temi di sistema (chiaro, scuro, come il sistema) oppure uno dei temi grafici."""
        if key not in dict(themes.MENU):
            key = "system"
        app = QApplication.instance()
        t = themes.THEMES.get(key)
        themes.current = t
        hints = QGuiApplication.styleHints()
        if t is None:
            app.setStyleSheet("")
            if app.style().objectName().lower() != self._base_style.lower():
                app.setStyle(self._base_style)
            app.setPalette(QPalette())           # di nuovo i colori del sistema
            hints.setColorScheme({"system": Qt.ColorScheme.Unknown, "light": Qt.ColorScheme.Light,
                                  "dark": Qt.ColorScheme.Dark}[key])
        else:
            # la cornice della finestra segue la luminosita' del tema
            hints.setColorScheme(Qt.ColorScheme.Dark if t["dark"] else Qt.ColorScheme.Light)
            if app.style().objectName().lower() != "fusion":
                app.setStyle("Fusion")
            app.setPalette(themes.palette(t))
            app.setStyleSheet(themes.stylesheet(t))
        self.settings.setValue("theme", key)
        self.theme_actions[key].setChecked(True)
        for w in app.allWidgets():
            if isinstance(w, Framed):
                w.restyle()
        self.apply_text_size(self._text_size)
        QTimer.singleShot(0, self.refresh_colors)
        QTimer.singleShot(250, self.refresh_colors)     # il sistema applica i colori in ritardo

    def refresh_colors(self, *_a) -> None:
        """Dopo un cambio di tema riporta OGNI widget, visibile o nascosto, ai colori
        del tema in uso. Qt lascia indietro i widget nascosti e quelli che un foglio
        di stile aveva colorato: qui ognuno torna a ereditare la tavolozza
        dell'applicazione e viene ripassato allo stile."""
        app = QApplication.instance()
        style = app.style()
        for w in app.allWidgets():
            own = w.styleSheet()
            w.setPalette(QPalette())             # nessun colore proprio: eredita di nuovo
            style.unpolish(w)
            style.polish(w)
            if own:                              # i pochi fogli di stile dei singoli widget
                w.setStyleSheet("")
                w.setStyleSheet(own)
            w.update()
        # le griglie a due temi (comparato, rivoluzione x radix) non hanno caselle velate
        if (self.chart is not None and self.chart_widget.radix is None
                and not (self.overlay and self.overlay.get("kind") == "syn")):
            self.fill_grid(self.chart)           # le caselle velate prendono il colore nuovo

    def float_pages(self, floating: bool) -> None:
        for i, d in enumerate(self.docks[1:]):
            d.setVisible(True)
            d.setFloating(floating)
            if floating:
                d.resize(520, 560)
                d.move(self.x() + 80 + i * 36, self.y() + 90 + i * 36)

    def reset_layout(self) -> None:
        self.restoreState(self._default_state)
        self._fit_pending = True
        QTimer.singleShot(80, self.fit_right_panel)    # dopo che la disposizione si e' assestata

    def grid_width(self) -> int:
        """Larghezza che serve al pannello per mostrare tutta la griglia degli aspetti."""
        t = self.t_grid
        if t.columnCount() == 0:
            return 0
        need = t.verticalHeader().width() + sum(t.columnWidth(c) for c in range(t.columnCount()))
        need += 2 * t.frameWidth() + 20          # qualche punto in piu': niente barra di scorrimento
        frame = t.parentWidget()
        if isinstance(frame, Framed):
            m = frame.layout().contentsMargins()
            need += m.left() + m.right()
        return need

    def fit_right_panel(self) -> None:
        """Apre il pannello di destra alla larghezza della griglia. Vale come misura
        di partenza: il divisore resta libero e la scelta fatta a mano viene ricordata."""
        need = self.grid_width()
        if not self._fit_pending or need == 0:
            return
        room = self.width() - self.docks[0].width() - 320      # lascia spazio al grafico
        self.resizeDocks([self.docks[1]], [max(260, min(need, room))], Qt.Horizontal)
        self._fit_pending = False
        self.settings.setValue("pannello_griglia", "1")

    def closeEvent(self, event) -> None:
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("state", self.saveState())
        super().closeEvent(event)

    # --- orbite --------------------------------------------------------
    def orb_sets(self) -> dict[str, list[float]]:
        def load(name: str, default: list[float]) -> list[float]:
            try:
                vals = [float(x) for x in str(self.settings.value("orbs_" + name, "")).split(",")]
            except ValueError:
                vals = []
            return vals if len(vals) == len(ASPECTS) else [float(v) for v in default]
        return {"A": [float(v) for v in ORBS_A], "B": load("B", ORBS_STRETTE),
                "C": load("C", ORBS_A)}

    def edit_orbs(self) -> None:
        dlg = OrbsDialog(self.orb_sets(), self.orb_box.currentText(), self)
        if dlg.exec() != QDialog.Accepted:
            return
        for name in ("B", "C"):
            self.settings.setValue("orbs_" + name, ",".join(f"{v:g}" for v in dlg.values(name)))
        if self.orb_box.currentText() == dlg.adopted:
            self.recompute()
        else:
            self.orb_box.setCurrentText(dlg.adopted)

    # --- archivi -------------------------------------------------------
    def reload_archives(self, select_id: int | None = None) -> None:
        if select_id is None:
            select_id = self.archive_box.currentData() or int(self.settings.value("archive", 0))
        self.archive_box.blockSignals(True)
        self.archive_box.clear()
        for aid, name, n in self.db.archives():
            self.archive_box.addItem(f"{name} ({n})", aid)
        i = self.archive_box.findData(select_id)
        self.archive_box.setCurrentIndex(max(i, 0))
        self.archive_box.blockSignals(False)
        self.welcome.set_count(sum(a[2] for a in self.db.archives()))
        self.reload_subjects()

    def reload_subjects(self, *_args, select_id: int | None = None) -> None:
        aid = self.archive_box.currentData()
        self.subject_list.blockSignals(True)
        self.subject_list.clear()
        subjects = self.db.subjects(aid, self.search.text()) if aid else []
        for s in subjects:
            it = QListWidgetItem(s.name)
            it.setData(Qt.UserRole, s)
            it.setToolTip(f"{s.date_text()}  {s.place}")
            self.subject_list.addItem(it)
            if s.id == select_id:
                self.subject_list.setCurrentItem(it)
        self.subject_list.blockSignals(False)
        self.count_label.setText("1 soggetto" if len(subjects) == 1
                                 else f"{len(subjects)} soggetti")
        if select_id is not None:
            self.subject_selected(self.subject_list.currentItem())

    def new_archive(self) -> None:
        name, ok = QInputDialog.getText(self, "Nuovo archivio", "Nome dell'archivio:")
        if ok and name.strip():
            self.reload_archives(self.db.create_archive(name))

    def delete_archive(self) -> None:
        aid = self.archive_box.currentData()
        if aid is None:
            return
        name = self.archive_box.currentText()
        if QMessageBox.question(
                self, "Elimina archivio",
                f"Eliminare l'archivio {name} con tutti i suoi soggetti?\n"
                "L'operazione non può essere annullata.") == QMessageBox.Yes:
            self.db.delete_archive(aid)
            if not self.db.archives():
                self.db.create_archive("BASE")
            self.show_subject(None)
            self.reload_archives()

    def import_explorer(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Cartella di Explorer (quella con i file .ST1 .ST2 .ST3)",
            self.settings.value("import_dir", ""))
        if not folder:
            return
        self.settings.setValue("import_dir", folder)
        names = archive_names(folder)
        if not names:
            QMessageBox.information(self, "Importazione",
                                    "Nessun archivio di Explorer trovato in questa cartella.")
            return
        dlg = ImportDialog(folder, self)
        if dlg.exec() != QDialog.Accepted:
            return
        report, last = [], None
        for name in dlg.selected():
            recs, warns = read_archive(folder, name)
            n = self.db.import_explorer(name, recs)
            last = self.db.create_archive(name)
            report.append(f"{name}: {n} soggetti importati"
                          + (f", {len(recs) - n} già presenti" if len(recs) - n else ""))
            report += [f"   • {w}" for w in warns]
        self.reload_archives(last)
        QMessageBox.information(self, "Importazione completata", "\n".join(report))

    # --- soggetti ------------------------------------------------------
    def subject_selected(self, item: QListWidgetItem | None, _prev=None) -> None:
        self.natal = item.data(Qt.UserRole) if item else None
        self.show_subject(self.natal)

    # --- previsioni ------------------------------------------------------
    def need_natal(self) -> Subject | None:
        if self.natal is None:
            QMessageBox.information(self, "Previsioni",
                                    "Seleziona prima un soggetto dall'archivio.")
        return self.natal

    def subject_tz(self, s: Subject) -> str:
        return s.tz_name or geo.tz_at(round(s.lat, 3), round(s.lon, 3))

    def need_base(self) -> Subject | None:
        """Tema su cui lavorano rivoluzioni e transiti: il tema integrato o di
        gruppo visualizzato, altrimenti il soggetto richiamato dall'archivio."""
        if self.current is not None and self.current.pair:
            return self.current
        return self.need_natal()

    def natal_chart(self, s: Subject):
        if s.pair or s.harmonic or s.jd is not None:
            return self.chart_for(s)
        jd = julian_day(s.year, s.month, s.day, s.hour, s.minute, s.utc_offset, s.calendar)
        return compute_chart(jd, s.lat, s.lon, self.house_box.currentText(),
                             self.node_box.currentIndex() == 1,
                             self.orb_sets()[self.orb_box.currentText()])

    def unselect_list(self) -> None:
        self.subject_list.blockSignals(True)
        self.subject_list.setCurrentItem(None)
        self.subject_list.blockSignals(False)

    def chart_for(self, s: Subject):
        """Tema del soggetto (o della coppia) con le opzioni correnti."""
        hs, tn = self.house_box.currentText(), self.node_box.currentIndex() == 1
        orbs, minor = self.orb_sets()[self.orb_box.currentText()], self.minor_box.isChecked()
        aster, chiron = self.aster_box.isChecked(), self.chiron_box.isChecked()
        if s.harmonic:
            base, n, method = s.harmonic
            return harmonic(self.chart_for(base), n, method, orbs, minor)
        if s.pair and s.pair[2] == "gruppo":
            members = [s.pair[0]] + list(s.pair[1])
            return composite_group([self.chart_for(x) for x in members], s.lat, hs, orbs, minor)
        if s.pair:
            a, b, mode = s.pair
            ca, cb = self.chart_for(a), self.chart_for(b)
            if mode == "hand":
                return composite_hand(ca, cb, s.lat, hs, orbs, minor)
            return composite_spacetime(ca, cb, hs, tn, orbs, minor, aster, chiron)
        jd = s.jd if s.jd is not None else julian_day(
            s.year, s.month, s.day, s.hour, s.minute, s.utc_offset, s.calendar)
        return compute_chart(jd, s.lat, s.lon, hs, tn, orbs, minor, aster, chiron)

    def do_couple(self) -> None:
        s = self.need_natal()
        if s is None:
            return
        dlg = CoupleDialog(self.db, s, self.subject_tz(s), self.archive_box.currentData(), self)
        if dlg.exec() != QDialog.Accepted or dlg.partner is None:
            return
        b = dlg.partner
        if dlg.mode == "comparato":
            self.overlay = dict(kind="syn", subject=b)
            self.current = s
            self.recompute()
            return
        pl = dlg.place
        hand = dlg.mode == "hand"
        r = Subject(name=f"{s.name} & {b.name}", pair=(s, b, dlg.mode),
                    kind="TEMA INTEGRATO (R.Hand)" if hand else "TEMA INTEGRATO SPAZIOTEMPO",
                    lat=pl["lat"] if hand else (s.lat + b.lat) / 2,
                    lon=pl["lon"] if hand else (s.lon + b.lon) / 2,
                    place=pl["name"] if hand else "", country=pl["country"] if hand else "")
        self.unselect_list()
        self.show_subject(r)

    def fill_cross_grid(self, a_chart, b_chart, cross: list) -> None:
        """Griglia di sinastria: righe = primo soggetto, colonne = secondo."""
        keys = ASPECT_POINT_KEYS[:12] + ASTEROID_KEYS + ASPECT_POINT_KEYS[12:]
        rows = [p for k in keys for p in a_chart.points if p.key == k]
        cols = [p for k in keys for p in b_chart.points if p.key == k]
        found = {(x.p1.key, x.p2.key): x for x in cross}
        colors = {"cong": "#2e9e44", "opp": "#e0443a", "quad": "#e0443a",
                  "trig": "#3d8bef", "sest": "#3d8bef"}
        sym = QFont()
        sym.setFamilies(SYMBOL_FONTS)
        sym.setPointSize(self.t_grid.font().pointSize() + 2)
        t = self.t_grid
        t.clear()
        t.setRowCount(len(rows))
        t.setColumnCount(len(cols))
        for pts, make in ((cols, t.setHorizontalHeaderItem), (rows, t.setVerticalHeaderItem)):
            for i, p in enumerate(pts):
                h = QTableWidgetItem(p.glyph)
                h.setFont(sym)
                h.setToolTip(p.name)
                make(i, h)
        for i, p in enumerate(rows):
            for j, q in enumerate(cols):
                it = QTableWidgetItem("")
                x = found.get((p.key, q.key))
                if x:
                    it.setText(f"{ASPECT_GLYPHS[x.key]}\n{x.orb:.1f}")
                    it.setFont(sym)
                    it.setForeground(QColor(colors.get(x.key, "#8e8e93")))
                    it.setToolTip(f"{p.name} {x.name.lower()} {q.name}\nscarto {x.orb:.2f}° "
                                  f"(orbita {x.max_orb:g}°)")
                it.setTextAlignment(Qt.AlignCenter)
                t.setItem(i, j, it)
        t.resizeColumnsToContents()
        t.resizeRowsToContents()

    def analysis(self, factory) -> None:
        """Funzioni secondarie: si applicano al tema visualizzato in questo momento."""
        if self.chart is None or self.current is None:
            QMessageBox.information(self, "Analisi", "Seleziona prima un soggetto.")
            return
        factory(self.chart, self.current.name, self).exec()

    def do_harmonic(self) -> None:
        s = self.current
        if s is None:
            QMessageBox.information(self, "Tema di armonica", "Seleziona prima un soggetto.")
            return
        base = s.harmonic[0] if s.harmonic else s
        birth = None if (base.pair or base.jd is not None) else julian_day(
            base.year, base.month, base.day, base.hour, base.minute, base.utc_offset, base.calendar)
        dlg = HarmonicDialog(birth, self)
        if dlg.exec() != QDialog.Accepted:
            return
        n, method = dlg.number.value(), dlg.method()
        r = Subject(**{f: getattr(base, f) for f in (
            "year", "month", "day", "hour", "minute", "utc_offset", "tz_name", "calendar",
            "lat", "lon", "place", "country")},
            name=f"{base.name} — Armonica {n}", kind=f"TEMA DI ARMONICA {n}",
            harmonic=(base, n, method), pair=None)
        self.unselect_list()
        self.show_subject(r)

    def do_biorhythm(self) -> None:
        s = self.need_natal()
        if s is None:
            return
        partner = self.overlay["subject"] if self.overlay and self.overlay.get("kind") == "syn" else None
        BiorhythmDialog(s, partner, self).exec()

    def do_lunations(self) -> None:
        s = self.natal
        if s is not None:
            tz, lon = self.subject_tz(s), s.lon
            jd_birth = julian_day(s.year, s.month, s.day, s.hour, s.minute, s.utc_offset,
                                  s.calendar)
        else:
            tz, lon, jd_birth = "Europe/Rome", 12.5, None
        dlg = LunationsDialog(tz, lon, jd_birth, self)
        if dlg.exec() != QDialog.Accepted or dlg.chosen is None:
            return
        jd, label = dlg.chosen
        y, m, d, h, mi, off, cal = jd_to_local(jd, tz, lon)
        base = s or Subject(place="ROMA", country="ITALIA", lat=41.9, lon=12.5)
        r = Subject(name=(f"{s.name} — " if s else "") + label, year=y, month=m, day=d,
                    hour=h, minute=mi, utc_offset=off, tz_name=tz, calendar=cal,
                    lat=base.lat, lon=base.lon, place=base.place, country=base.country,
                    jd=jd, kind="TEMA DELLA " + label.upper())
        self.unselect_list()
        self.show_subject(r)

    def do_archive_search(self) -> None:
        dlg = ArchiveSearchDialog(self.db, self.archive_box.currentData(), self)
        if dlg.exec() == QDialog.Accepted and dlg.chosen is not None:
            self.search.clear()
            self.reload_archives(dlg.chosen.archive_id)
            self.reload_subjects(select_id=dlg.chosen.id)

    def _pick_archive(self, title: str, exclude: int | None) -> int | None:
        items = [(name, aid) for aid, name, _n in self.db.archives() if aid != exclude]
        if not items:
            QMessageBox.information(self, title, "Non ci sono altri archivi: creane uno "
                                    "dal menu File.")
            return None
        name, ok = QInputDialog.getItem(self, title, "Archivio di destinazione:",
                                        [i[0] for i in items], 0, False)
        return dict(items)[name] if ok else None

    def copy_subject(self) -> None:
        s = self.current
        if s is None or s.id is None:
            QMessageBox.information(self, "Copia soggetto",
                                    "Seleziona prima un soggetto dall'archivio.")
            return
        dest = self._pick_archive("Copia soggetto", s.archive_id)
        if dest is not None:
            self.db.copy_subject(s, dest)
            self.reload_archives()
            self.statusBar().showMessage(f"{s.name} copiato.", 5000)

    def merge_archive(self) -> None:
        src = self.archive_box.currentData()
        dest = self._pick_archive("Fusione archivi", src)
        if src is not None and dest is not None:
            n = self.db.merge_archive(src, dest)
            self.reload_archives()
            QMessageBox.information(self, "Fusione archivi",
                                    f"{n} soggetti copiati nell'archivio di destinazione.\n"
                                    "L'archivio di origine non è stato modificato.")

    def apply_chart_opts(self, *_a) -> None:
        for key, action in self.chart_opts.items():
            self.settings.setValue("chart_" + key, "true" if action.isChecked() else "false")
        self.settings.setValue("chart_aspect_set", self.aspect_box.currentData())
        self.chart_widget.opts = {k: a.isChecked() for k, a in self.chart_opts.items()}
        self.chart_widget.opts["aspect_set"] = self.aspect_box.currentData()
        self.chart_widget.update()

    def _plain_chart(self, title: str) -> Subject | None:
        """Tema su cui hanno senso rilocazione e variazione d'ora (non integrati o armoniche)."""
        s = self.current
        if s is None or self.chart is None:
            QMessageBox.information(self, title, "Seleziona prima un soggetto.")
            return None
        if s.pair or s.harmonic:
            QMessageBox.information(self, title, "Questa funzione si applica a un tema eretto "
                                    "per un istante preciso, non a temi integrati o di armonica.")
            return None
        return s

    def _derived(self, base: Subject, jd: float, place: dict | None, suffix: str) -> Subject:
        lat = place["lat"] if place else base.lat
        lon = place["lon"] if place else base.lon
        tz = (place["tz_name"] if place else "") or geo.tz_at(round(lat, 3), round(lon, 3)) \
            or base.tz_name
        y, m, d, h, mi, off, cal = jd_to_local(jd, tz, lon)
        root = base.name.split(" — ")[0] if suffix in base.name else base.name
        return Subject(name=f"{root} — {suffix}", year=y, month=m, day=d, hour=h, minute=mi,
                       utc_offset=off, tz_name=tz, calendar=cal, lat=lat, lon=lon,
                       place=place["name"] if place else base.place,
                       country=place["country"] if place else base.country,
                       jd=jd, kind=base.kind, radix=base.radix)

    def do_relocation(self) -> None:
        s = self._plain_chart("Rilocazione")
        if s is None:
            return
        dlg = RelocationDialog(s, self.subject_tz(s), self)
        if dlg.exec() == QDialog.Accepted:
            r = self._derived(s, self.chart.jd_ut, dlg.place, "rilocato a " + dlg.place["name"])
            self.unselect_list()
            self.show_subject(r)

    def do_time_shift(self) -> None:
        s = self._plain_chart("Variazione ora evento")
        if s is None:
            return
        jd0 = self.chart.jd_ut

        def shift(minutes: int) -> str:
            r = self._derived(s, jd0 + minutes / 1440.0, None, "variazione ora")
            self.unselect_list()
            self.show_subject(r)
            return f"{r.date_text()}  {r.offset_text()}"
        TimeShiftDialog(shift, self).exec()

    def do_local_space(self) -> None:
        s = self._plain_chart("Spazio Locale")
        if s is not None:
            LocalSpaceDialog(self.chart, s, self).exec()

    def do_trutina(self) -> None:
        s = self.need_natal()
        if s is None:
            return
        jd = julian_day(s.year, s.month, s.day, s.hour, s.minute, s.utc_offset, s.calendar)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            res = trutina(jd, s.lat, s.lon)
        finally:
            QApplication.restoreOverrideCursor()
        dlg = TrutinaDialog(s.name, res, self.subject_tz(s), s.lon, self)
        if dlg.exec() != QDialog.Accepted or dlg.choice is None:
            return
        label, kind = {"conception": ("concepimento", "TEMA DEL CONCEPIMENTO"),
                       "rectified": ("nascita rettificata", "TEMA DI NASCITA RETTIFICATO"),
                       "rect_conception": ("concepimento rettificato",
                                           "TEMA DEL CONCEPIMENTO (RETTIFICATO)")}[dlg.choice]
        r = self._derived(s, res[dlg.choice], None, label)
        r.kind = kind
        self.unselect_list()
        self.show_subject(r)

    def do_quick_compare(self) -> None:
        s = self.need_natal()
        if s is not None:
            QuickCompareDialog(self.db, s, self.chart_for,
                               self.orb_sets()[self.orb_box.currentText()],
                               self.archive_box.currentData(), self).exec()

    def move_subjects(self) -> None:
        aid = self.archive_box.currentData()
        if aid is None:
            return
        dlg = MoveSubjectsDialog(self.db, aid, self)
        if dlg.exec() == QDialog.Accepted and dlg.done_count:
            self.natal = None
            self.show_subject(None)
            self.reload_archives()
            self.statusBar().showMessage(f"{dlg.done_count} soggetti trasferiti.", 6000)

    def do_astromap(self) -> None:
        s = self._plain_chart("Astrocartografia")
        if s is not None:
            AstroMapDialog(self.chart, s, self).exec()

    def do_jonas(self) -> None:
        s = self.need_natal()
        if s is not None:
            JonasDialog(self.natal_chart(s), s.name, self.subject_tz(s), s.lon, self).exec()

    def transit_tool(self, dialog) -> None:
        s = self.need_base()
        if s is not None:
            dialog(self.natal_chart(s), s.name, self.subject_tz(s), s.lon, self).exec()

    def do_graphiscope(self) -> None:
        s = self.need_base()
        if s is not None:
            GraphiScopeDialog(self.natal_chart(s), s.name, self).exec()

    def do_group(self) -> None:
        s = self.need_natal()
        if s is None:
            return
        dlg = GroupDialog(self.db, s, self.subject_tz(s), self.archive_box.currentData(), self)
        if dlg.exec() != QDialog.Accepted or not dlg.members:
            return
        pl = dlg.place
        names = " & ".join(x.name for x in [s] + dlg.members)
        r = Subject(name=names, pair=(s, dlg.members, "gruppo"), kind="TEMA INTEGRATO DI GRUPPO",
                    lat=pl["lat"], lon=pl["lon"], place=pl["name"], country=pl["country"])
        self.unselect_list()
        self.show_subject(r)

    def print_sheet(self) -> None:
        if self.chart is None or self.current is None:
            QMessageBox.information(self, "Stampa", "Seleziona prima un soggetto.")
            return
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QPageLayout, QPainter
        from .sheet import draw_sheet
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageOrientation(QPageLayout.Landscape)
        if QPrintDialog(printer, self).exec() != QDialog.Accepted:
            return
        w = self.chart_widget
        p = QPainter(printer)
        page = QRectF(p.viewport())
        # il foglio e' in formato A4: lo adatta alla pagina mantenendo le proporzioni
        h = min(page.height(), page.width() / 1.4142)
        draw_sheet(p, QRectF(page.left(), page.top(), h * 1.4142, h), w.chart, w.lines,
                   w.outer, w.cross, w.outer_title, w.opts, w.radix, w.radix_cross)
        p.end()

    def export_archive_list(self) -> None:
        aid = self.archive_box.currentData()
        if aid is None:
            return
        name = self.archive_box.currentText().split(" (")[0]
        path, _ = QFileDialog.getSaveFileName(self, "Esporta elenco dell'archivio",
                                              f"Archivio {name}.txt", "*.txt")
        if not path:
            return
        subjects = self.db.subjects(aid)
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"ARCHIVIO {name} - {len(subjects)} soggetti\n\n")
            for s in subjects:
                f.write(f"{s.name:<38} {s.date_text()} {s.offset_text():<9} "
                        f"{s.coords_text()}  {s.place}"
                        + (f"  [{s.activity}]" if s.activity else "") + "\n")
        self.statusBar().showMessage(f"Elenco salvato in {path}", 6000)

    def do_progressed(self) -> None:
        s = self.need_natal()
        if s is None:
            return
        dlg = ProgressedDialog(s, self)
        if dlg.exec() != QDialog.Accepted:
            return
        tz = self.subject_tz(s)
        y, m, d = dlg.date_parts()
        jd_birth = julian_day(s.year, s.month, s.day, s.hour, s.minute, s.utc_offset,
                              s.calendar)
        target = local_to_jd(y, m, d, 12, 0, tz, s.lon)
        true_sun = dlg.true.isChecked()
        jd = progressed_jd(jd_birth, target, true_sun)
        py, pm, pd, ph, pmi, off, cal = jd_to_local(jd, tz, s.lon)
        r = Subject(name=f"{s.name} — Tema Progresso al {d:02d}/{m:02d}/{y}",
                    year=py, month=pm, day=pd, hour=ph, minute=pmi, utc_offset=off,
                    tz_name=tz, calendar=cal, lat=s.lat, lon=s.lon, place=s.place,
                    country=s.country, jd=jd,
                    kind="TEMA PROGRESSO (" + ("Sole Vero" if true_sun else "Sole Medio") + ")")
        self.unselect_list()
        self.show_subject(r)

    def do_directions(self) -> None:
        s = self.need_natal()
        if s is not None:
            DirectionsDialog(s, self.natal_chart(s), self.subject_tz(s), self).exec()

    def do_return(self) -> None:
        s = self.need_base()
        if s is None:
            return
        dlg = ReturnsDialog(s, self.natal_chart(s), self.subject_tz(s), self)
        if dlg.exec() != QDialog.Accepted or dlg.jd is None:
            return
        self.unselect_list()
        self.show_subject(self.return_subject(s, dlg.jd, dlg.place, dlg.label))

    def return_subject(self, s: Subject, jd: float, pl: dict, label: str) -> Subject:
        """Tema della rivoluzione di `s`: ricorda il tema di nascita (radix), di cui
        grafico e tabella riportano le case e gli aspetti con i pianeti della rivoluzione."""
        y, m, d, h, mi, off, cal = jd_to_local(jd, pl["tz_name"], pl["lon"])
        return Subject(name=f"{s.name} — {label}", year=y, month=m, day=d, hour=h,
                       minute=mi, utc_offset=off, tz_name=pl["tz_name"], calendar=cal,
                       lat=pl["lat"], lon=pl["lon"], place=pl["name"], country=pl["country"],
                       kind=label.upper(), jd=jd, radix=s)

    def do_transit(self) -> None:
        s = self.need_base()
        if s is None:
            return
        tz = self.subject_tz(s)
        dlg = TransitDialog(tz, self)
        if dlg.exec() != QDialog.Accepted:
            return
        jd = local_to_jd(*dlg.parts(), tz, s.lon)
        self.overlay = dict(jd=jd, orb=dlg.orb.value(),
                            label=f"{format_jd(jd, tz, s.lon)} ({tz_caption(tz)})")
        self.current = s
        self.recompute()

    def close_transit(self) -> None:
        self.overlay = None
        self.recompute()

    def do_search(self) -> None:
        s = self.need_base()
        if s is not None:
            TransitSearchDialog(s, self.natal_chart(s), self.subject_tz(s), self).exec()

    def do_table(self) -> None:
        s = self.need_base()
        if s is not None:
            TransitTableDialog(s, self.natal_chart(s), self.subject_tz(s), self).exec()

    def transit_rows(self, cross: list, s: Subject) -> list[list[str]]:
        """Aspetti di transito con inizio, momento esatto e fine entro l'orbita."""
        ov, tz, rows = self.overlay, self.subject_tz(s), []
        for a in sorted(cross, key=lambda a: a.orb):
            target = min(aspect_targets(a.p2.lon, a.angle),
                         key=lambda t: abs(sdiff(a.p1.lon, t)))
            start, end = orb_window(a.p1.key, target, ov["orb"], ov["jd"])
            exact = None
            if start is not None and end is not None:
                found = crossings(a.p1.key, target, start, end)
                if found:
                    exact = min(found, key=lambda x: abs(x - ov["jd"]))
            rows.append([a.p1.name, ASPECT_GLYPHS[a.key], a.name, a.p2.name,
                         f"{a.orb:.2f}°", "><" if a.applying else "<>",
                         format_jd(start, tz, s.lon, False), format_jd(exact, tz, s.lon),
                         format_jd(end, tz, s.lon, False)])
        return rows

    def new_subject(self) -> None:
        base = self.current
        s = Subject(archive_id=self.archive_box.currentData())
        if base:  # parte dall'ultima localita' usata
            s.place, s.country, s.lat, s.lon = base.place, base.country, base.lat, base.lon
            s.tz_name = base.tz_name or "Europe/Rome"
        if SubjectDialog(self.db, s, self).exec() == QDialog.Accepted:
            self.db.save_subject(s)
            self.search.clear()
            self.reload_archives(s.archive_id)
            self.reload_subjects(select_id=s.id)

    def edit_subject(self) -> None:
        s = self.current
        if s is None or s.id is None:
            return
        if SubjectDialog(self.db, s, self).exec() == QDialog.Accepted:
            self.db.save_subject(s)
            self.reload_archives(s.archive_id)
            self.reload_subjects(select_id=s.id)

    def delete_subject(self) -> None:
        s = self.current
        if s is None or s.id is None:
            return
        if QMessageBox.question(self, "Elimina soggetto",
                                f"Eliminare {s.name} dall'archivio?") == QMessageBox.Yes:
            self.db.delete_subject(s.id)
            self.show_subject(None)
            self.reload_archives()

    def chart_of_now(self) -> None:
        now = dt.datetime.now().astimezone()
        base = self.current
        s = Subject(name="Tema del momento", year=now.year, month=now.month, day=now.day,
                    hour=now.hour, minute=now.minute,
                    utc_offset=now.utcoffset().total_seconds() / 3600.0, tz_name="")
        if base:
            s.place, s.country, s.lat, s.lon = base.place, base.country, base.lat, base.lon
        else:
            s.place, s.country = "ROMA", "ITALIA"
        self.unselect_list()
        self.show_subject(s)

    # --- calcolo e visualizzazione ---------------------------------------
    def show_subject(self, s: Subject | None) -> None:
        self.current = s
        self.overlay = None
        self.recompute()

    def recompute(self, *_args) -> None:
        self.settings.setValue("house", self.house_box.currentText())
        self.settings.setValue("node", self.node_box.currentIndex())
        self.settings.setValue("orbs", self.orb_box.currentIndex())
        self.settings.setValue("minor", "true" if self.minor_box.isChecked() else "false")
        self.settings.setValue("asteroids", "true" if self.aster_box.isChecked() else "false")
        self.settings.setValue("chiron_xy", "true" if self.chiron_box.isChecked() else "false")
        self.statusBar().clearMessage()
        if self.archive_box.currentData():
            self.settings.setValue("archive", self.archive_box.currentData())
        s = self.current
        if s is None:
            self.chart = None
            self.chart_widget.set_chart(None, [])
            self.stack.setCurrentIndex(0)
            self.welcome.set_count(sum(a[2] for a in self.db.archives()))
            self.setWindowTitle("Urania")
            for t in (self.t_points, self.t_houses, self.t_aspects, self.t_grid):
                t.setRowCount(0)
            self.t_grid.setColumnCount(0)
            self.report.clear()
            self.info.clear()
            return
        ch = self.chart_for(s)
        jd = ch.jd_ut
        if ch.missing:
            self.statusBar().showMessage(
                "Non calcolabili per questa data: " + ", ".join(ch.missing))
        self.chart = ch
        cal = "" if s.calendar.upper().startswith("GR") else " (cal. giuliano)"
        sub1 = f"{s.date_text()}{cal}  {s.offset_text()}"
        sub2 = f"{s.place}  {s.coords_text()}".strip()
        sub3 = f"{ch.house_system} · {self.node_box.currentText()}"
        if s.harmonic:
            sub3 = ch.house_system
        if s.pair:
            pa, pb, mode = s.pair
            sub1 = (f"{pa.date_text()}  ·  {pb.date_text()}" if mode != "gruppo"
                    else f"Gruppo di {len(pb) + 1} persone")
            sub2 = (f"Residenza: {s.place}  {s.coords_text()}" if mode in ("hand", "gruppo")
                    else f"Media di date e coordinate  {s.coords_text()}")
            sub3 = f"{s.kind.title()} · {ch.house_system}"
        outer, cross, lines = None, None, [s.name, sub1, sub2, sub3]
        ov = self.overlay
        # rivoluzione: case del radix nel cerchio interno e aspetti rivoluzione x radix
        radix = rcross = None
        if s.radix is not None and not ov:
            radix = self.chart_for(s.radix)
            rcross = synastry_aspects(ch, radix, self.orb_sets()[self.orb_box.currentText()],
                                      self.minor_box.isChecked())
            lines = [s.name, f"Data rivoluzione: {sub1}", f"Residenza: {sub2}"]
            if not s.radix.pair:
                lines.append(f"Data di nascita: {s.radix.date_text()}  {s.radix.offset_text()}")
            lines.append(sub3)
        self.chart_widget.radix, self.chart_widget.radix_cross = radix, rcross
        syn = bool(ov) and ov.get("kind") == "syn"
        olabel = "Transito: "
        if syn:
            other = ov["subject"]
            outer = self.chart_for(other)
            cross = synastry_aspects(ch, outer, self.orb_sets()[self.orb_box.currentText()],
                                     self.minor_box.isChecked())
            olabel = other.name.title() + ": "
            lines.append(f"Comparato con: {other.name}  {other.date_text()}  {other.place}")
        elif ov:
            # i transiti usano sempre il nodo medio, come la ricerca delle durate
            outer = compute_chart(ov["jd"], s.lat, s.lon, self.house_box.currentText())
            cross = cross_aspects(outer, ch, ov["orb"])
            lines.append(f"Transiti: {ov['label']} · orbita {ov['orb']:g}°")
        self.chart_widget.set_chart(ch, lines, outer, cross)
        self.chart_widget.outer_title = olabel.rstrip(": ") if outer else ""
        self.stack.setCurrentIndex(1)
        self.setWindowTitle(f"{s.name} — Urania")

        fill_table(self.t_points, [
            [p.glyph, p.name, format_lon(p.lon), f"{p.lon:8.4f}°",
             "" if p.is_angle else f"{p.lat:+.4f}°",
             "" if p.is_angle else f"{p.speed:+.4f}°",
             ROMAN[p.house - 1],
             "" if p.is_angle or p.speed == 0 else
             ("retrogrado" if p.retrograde else "diretto")]
            for p in ch.points] + [
            [p.glyph, olabel + p.name, format_lon(p.lon), f"{p.lon:8.4f}°",
             f"{p.lat:+.4f}°", f"{p.speed:+.4f}°", ROMAN[house_of(p.lon, ch.cusps) - 1],
             "" if p.is_angle else ("retrogrado" if p.retrograde else "diretto")]
            for p in (outer.points if outer else [])
            if not p.is_angle or (syn and p.key in ("asc", "mc"))],
            symbol_cols=(0,), right_cols=(3, 4, 5))
        fill_table(self.t_houses, [
            [ROMAN[i], format_lon(c), f"{c:8.4f}°",
             f"{(ch.cusps[(i + 1) % 12] - c) % 360:.2f}°"]
            for i, c in enumerate(ch.cusps)], right_cols=(2, 3))
        trows = self.transit_rows(cross, s) if ov and not syn else []
        if syn:
            fill_table(self.t_aspects, [
                [a.p1.name, ASPECT_GLYPHS[a.key], a.name, a.p2.name, f"{a.exact:.4f}°",
                 f"{a.orb:.2f}°", f"{a.max_orb:g}°"]
                for a in sorted(cross, key=lambda a: a.orb)],
                symbol_cols=(1,), right_cols=(4, 5, 6),
                headers=[s.name.title(), "", "Aspetto", other.name.title(), "Distanza",
                         "Scarto", "Orbita ammessa"])
        elif ov:
            fill_table(self.t_aspects, trows, symbol_cols=(1,), right_cols=(4,),
                       headers=["Transito", "", "Aspetto", "Radix", "Scarto", "Fase",
                                "Inizio", "Esatto", "Fine"])
        else:
            fill_table(self.t_aspects, [
                [a.p1.name, ASPECT_GLYPHS[a.key], a.name, a.p2.name, f"{a.exact:.4f}°",
                 f"{a.orb:.2f}°", f"{a.max_orb:g}°",
                 "in avvicinamento" if a.applying else "in separazione"]
                for a in sorted(ch.aspects, key=lambda a: a.orb)],
                symbol_cols=(1,), right_cols=(4, 5, 6),
                headers=["Punto", "", "Aspetto", "Punto", "Distanza", "Scarto",
                         "Orbita ammessa", "Fase"])
        if syn:
            self.fill_cross_grid(ch, outer, cross)
        elif radix is not None:      # righe = pianeti della rivoluzione, colonne = radix
            self.fill_cross_grid(ch, radix, rcross)
        else:
            self.fill_grid(ch)
            QTimer.singleShot(0, self.fit_right_panel)
        text = text_report(f"{s.kind} - {s.name}", f"{sub1}   {sub2}", ch)
        if syn:
            text += "\n" + text_report(f"TEMA COMPARATO - {other.name}",
                                       f"{other.date_text()}   {other.place}", outer)
            for title, src, dst in ((f"PIANETI DI {other.name} NELLE CASE DI {s.name}", outer, ch),
                                    (f"PIANETI DI {s.name} NELLE CASE DI {other.name}", ch, outer)):
                text += "\n" + title.center(78).rstrip() + "\n"
                for p in src.points:
                    if not p.is_angle:
                        text += (f"      {p.name.upper():<17}{format_lon(p.lon).upper():<22}"
                                 f"{ROMAN[house_of(p.lon, dst.cusps) - 1]}\n")
            text += "\n" + f"ASPETTI TRA {s.name} E {other.name}".center(78).rstrip() + "\n"
            cells = [f"{a.p1.abbr:<4} {a.abbr} {a.p2.abbr:<4} ({a.orb:4.2f})"
                     for a in sorted(cross, key=lambda a: a.orb)]
            for i in range(0, len(cells), 3):
                text += "  " + "   ".join(cells[i:i + 3]) + "\n"
        elif ov:
            text += "\n" + f"TRANSITI DEL {ov['label'].upper()}".center(78).rstrip() + "\n"
            for p in outer.points:
                if not p.is_angle:
                    text += (f"      {p.name.upper():<17}{format_lon(p.lon).upper():<22}"
                             f"{ROMAN[house_of(p.lon, ch.cusps) - 1]:<5}"
                             f"{' R' if p.retrograde else ''}\n")
            text += "\n" + "ASPETTI DI TRANSITO (>< in avvicinamento, <> in separazione)".center(78).rstrip() + "\n"
            for r in trows:
                text += (f"  {r[5]} {r[4]:>6}  {r[0]:<12}{r[2]:<13}{r[3]:<17}"
                         f"{r[6]}  {r[7]}  {r[8]}\n")
        self.report.setPlainText(text)
        self.info.setPlainText("\n".join(x for x in [
            s.name, sub1, sub2,
            f"Stato: {s.country}" if s.country else "",
            f"Attività: {s.activity}" if s.activity else "",
            f"Classificazione: {s.classification}" if s.classification else "",
            f"Giorno giuliano (UT): {jd:.5f}", "", s.notes] if x is not None))

    def fill_grid(self, ch) -> None:
        """Griglia a doppia entrata: simbolo dell'aspetto e scarto in ogni casella."""
        keys = ASPECT_POINT_KEYS[:12] + ASTEROID_KEYS + ASPECT_POINT_KEYS[12:]
        pts = [p for k in keys for p in ch.points if p.key == k]
        found = {}
        for a in ch.aspects:
            found[(a.p1.key, a.p2.key)] = found[(a.p2.key, a.p1.key)] = a
        colors = {"cong": "#2e9e44", "opp": "#e0443a", "quad": "#e0443a",
                  "trig": "#3d8bef", "sest": "#3d8bef"}
        sym = QFont()
        sym.setFamilies(SYMBOL_FONTS)
        sym.setPointSize(self.t_grid.font().pointSize() + 2)
        t = self.t_grid
        t.clear()
        t.setRowCount(len(pts))
        t.setColumnCount(len(pts))
        for i, p in enumerate(pts):
            for make in (t.setHorizontalHeaderItem, t.setVerticalHeaderItem):
                h = QTableWidgetItem(p.glyph)
                h.setFont(sym)
                h.setToolTip(p.name)
                make(i, h)
        for i, p in enumerate(pts):
            for j, q in enumerate(pts):
                it = QTableWidgetItem("")
                a = found.get((p.key, q.key))
                if i == j:
                    it.setBackground(veil_color(t))
                elif j < i and a:
                    it.setText(f"{ASPECT_GLYPHS[a.key]}\n{a.orb:.1f}")
                    it.setFont(sym)
                    it.setForeground(QColor(colors.get(a.key, "#8e8e93")))
                    it.setToolTip(f"{p.name} {a.name.lower()} {q.name}\nscarto {a.orb:.2f}° "
                                  f"(orbita {a.max_orb:g}°), "
                                  + ("in avvicinamento" if a.applying else "in separazione"))
                it.setTextAlignment(Qt.AlignCenter)
                t.setItem(i, j, it)
        t.resizeColumnsToContents()
        t.resizeRowsToContents()

    # --- esportazioni ----------------------------------------------------
    def _export_path(self, title: str, ext: str) -> str | None:
        if self.chart is None or self.current is None:
            QMessageBox.information(self, title, "Seleziona prima un soggetto.")
            return None
        default = f"{self.current.name.title().replace('/', '-')}.{ext}"
        path, _ = QFileDialog.getSaveFileName(self, title, default, f"*.{ext}")
        return path or None

    def export_pdf(self) -> None:
        if path := self._export_path("Esporta grafico in PDF", "pdf"):
            self.chart_widget.export_pdf(path)

    def export_png(self) -> None:
        if path := self._export_path("Esporta grafico in PNG", "png"):
            self.chart_widget.export_png(path)

    def export_text(self) -> None:
        if path := self._export_path("Salva tabulato", "txt"):
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.report.toPlainText())

    def about(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Informazioni su Urania")
        box.setIconPixmap(logo_pixmap(96))
        box.setTextFormat(Qt.RichText)
        box.setText(
            f"<h2>Urania {__version__}</h2>"
            "<p style='font-size:14px'>Fatto da Andrea + Claude per Elisa ❤️</p>"
            "<p>Tema natale, coppia, rivoluzioni, transiti e direzioni.</p>"
            "Calcoli astronomici: Swiss Ephemeris (Astrodienst).<br>"
            "<b>Effemeridi disponibili</b>: Sole, Luna, pianeti, nodi e Luna Nera dal "
            "3000 a.C. al 3000 d.C. (6000 anni, calcolati al momento: non ci sono "
            "effemeridi annuali da preparare); asteroidi e Chirone dal 600 al 2399 "
            "(1800 anni); X e Y di Lisa Morpurgo (Eris e Rumina, orbite del JPL) dal "
            "1600 al 2400.<br>"
            "Località: GeoNames (geonames.org), licenza CC BY 4.0.<br>"
            f"Archivio: {self.db.path}"
            "<p>© 2026 Andrea Petrelli. Software libero, distribuito <b>senza alcuna "
            "garanzia</b> con licenza GNU AGPL-3.0: puoi darlo ad altri alle stesse "
            "condizioni. Codice sorgente: <a href='https://github.com/petrelliandrea/Urania'>"
            "github.com/petrelliandrea/Urania</a><br>"
            "Contiene Swiss Ephemeris (© Astrodienst AG, AGPL-3.0) e Qt "
            "(© The Qt Company, LGPL-3.0). I testi sono nel pulsante «Licenze».</p>")
        licenze = box.addButton("Licenze…", QMessageBox.ActionRole)
        box.setDefaultButton(box.addButton(QMessageBox.Ok))
        box.exec()
        if box.clickedButton() is licenze:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(geo.DATA_DIR / "licenze")))

    def check_updates(self, manual: bool = False) -> None:
        """Avvisa se su GitHub c'e' una versione piu' nuova. All'avvio lo fa al massimo
        una volta al giorno e resta in silenzio se non c'e' rete o non c'e' nulla di nuovo."""
        today = dt.date.today().isoformat()
        if not manual and (self.settings.value("updates", "true") != "true"
                           or self.settings.value("updates_day") == today):
            return
        if not hasattr(self, "_net"):
            self._net = updates.QNetworkAccessManager(self)

        def done(tag):
            if tag is None:
                if manual:
                    QMessageBox.warning(self, "Aggiornamenti",
                                        "Non riesco a controllare se c'è una versione nuova.\n"
                                        "Verifica il collegamento a Internet e riprova "
                                        "più tardi.")
                return
            self.settings.setValue("updates_day", today)
            if updates.newer(tag, __version__):
                self.offer_update(tag.lstrip("v"))
            elif manual:
                QMessageBox.information(self, "Aggiornamenti",
                                        f"Hai già l'ultima versione di Urania ({__version__}).")

        updates.check(self._net, done)

    def offer_update(self, version: str) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Aggiornamento disponibile")
        box.setIconPixmap(logo_pixmap(96))
        box.setTextFormat(Qt.RichText)
        box.setText(
            f"<h2>È disponibile Urania {version}</h2>"
            f"<p>Su questo computer c'è la versione {__version__}.</p>"
            "<p>Con <b>Scarica</b> si apre la pagina Internet da cui prendere la nuova "
            "versione. I tuoi archivi restano al loro posto.</p>")
        scarica = box.addButton("Scarica", QMessageBox.AcceptRole)
        box.addButton("Più tardi", QMessageBox.RejectRole)
        box.setDefaultButton(scarica)
        box.exec()
        if box.clickedButton() is scarica:
            QDesktopServices.openUrl(QUrl(updates.PAGE))


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Urania")
    app.setWindowIcon(app_icon())
    splash = QSplashScreen(splash_pixmap())
    splash.show()
    app.processEvents()
    path = default_db_path()
    install_error_handler(path.parent / "errori.txt")
    daily_backup(path)                       # prima di aprire l'archivio
    win = MainWindow(Database(path))
    # la schermata di avvio resta visibile almeno un secondo e mezzo
    QTimer.singleShot(1500, lambda: (win.show(), splash.finish(win)))
    QTimer.singleShot(4000, win.check_updates)       # a finestra aperta, senza rallentare l'avvio
    return app.exec()
