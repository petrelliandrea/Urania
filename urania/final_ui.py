"""Finestre dell'integrazione finale: Trutina, Spazio Locale, armoniche,
Comparazione Veloce, Transi-Scanner, Trans-Analysis, spostamento di soggetti."""
from __future__ import annotations

import datetime as dt
import math

from PySide6.QtCore import QDate, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPushButton, QRadioButton,
                               QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from .analysis_ui import TableDialog
from .astro import ASPECT_GLYPHS, ASPECT_POINT_KEYS, Chart, compute_chart, format_lon
from .chart_widget import ChartWidget
from .couple import synastry_aspects
from .extras_ui import BODY_COLORS, WorldMap, sym_font
from .final import (analysis_curves, direction_line, harmonic_of_age, local_space,
                    transit_candidates)
from .predict import BODY_INFO, cross_aspects, format_jd, local_to_jd
from .predict_ui import tz_caption

ASPECT_NAMES = {"cong": "congiunto", "sest": "sestile", "quad": "quadrato",
                "trig": "trigono", "opp": "opposto"}


# ---------------------------------------------------------------------------
class TrutinaDialog(QDialog):
    def __init__(self, name: str, result: dict, tz: str, lon: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Trutina di Hermes — {name}")
        self.choice: str | None = None
        r = result
        text = [f"<b>Luna di nascita {'crescente' if r['waxing'] else 'calante'}</b>.",
                f"Concepimento per l'ora di nascita dichiarata: "
                f"<b>{format_jd(r['conception'], tz, lon)}</b> ({tz_caption(tz)}).",
                f"A quell'istante l'Ascendente dista {abs(r['gap']):.1f}° dalla Luna di nascita."]
        if r["rectified"] is not None:
            m = r["shift"]
            text += ["",
                     f"<b>Ora di nascita rettificata: {format_jd(r['rectified'], tz, lon)}</b> "
                     f"({'+' if m >= 0 else '−'}{abs(m):.1f} minuti).",
                     f"Concepimento corrispondente: <b>{format_jd(r['rect_conception'], tz, lon)}</b>.",
                     "Con questa ora la Luna del concepimento cade "
                     f"{'sul Discendente' if r['on_dsc'] else 'sull’Ascendente'} di nascita e "
                     "l'Ascendente del concepimento sulla Luna di nascita.",
                     "" if r["classic"] else
                     "<i>Nota: la regola classica (Ascendente con Luna crescente, Discendente con "
                     "Luna calante) avrebbe richiesto una rettifica maggiore; "
                     "è stata scelta la più piccola.</i>"]
        else:
            text += ["", "Nessuna rettifica trovata entro un'ora."]
        text += ["", "<i>La validità di questo metodo non è mai stata dimostrata.</i>"]
        lab = QLabel("<br>".join(text))
        lab.setWordWrap(True)
        lab.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        lay.addWidget(lab)
        row = QHBoxLayout()
        for key, label, enabled in (("conception", "Tema del concepimento", True),
                                    ("rectified", "Tema di nascita rettificato", r["rectified"] is not None),
                                    ("rect_conception", "Concepimento rettificato", r["rectified"] is not None)):
            b = QPushButton(label)
            b.setEnabled(enabled)
            b.clicked.connect(lambda _=False, k=key: self.pick(k))
            row.addWidget(b)
        close = QPushButton("Chiudi")
        close.clicked.connect(self.reject)
        row.addWidget(close)
        lay.addLayout(row)

    def pick(self, key: str) -> None:
        self.choice = key
        self.accept()


# ---------------------------------------------------------------------------
class CompassRose(QWidget):
    """Tema su Spazio Locale: i pianeti disposti secondo l'azimut, Nord in alto."""

    def __init__(self, rows: list):
        super().__init__()
        self.rows = rows
        self.setMinimumSize(520, 520)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        fg = self.palette().windowText().color()
        faint = QColor(fg)
        faint.setAlpha(60)
        c = QPointF(self.width() / 2, self.height() / 2)
        R = min(self.width(), self.height()) / 2 - 46

        def pt(az: float, r: float) -> QPointF:
            a = math.radians(az)
            return QPointF(c.x() + r * math.sin(a), c.y() - r * math.cos(a))
        p.setPen(QPen(fg, 1.5))
        p.drawEllipse(c, R, R)
        p.setPen(QPen(faint, 1))
        p.drawEllipse(c, R * 0.5, R * 0.5)
        f = p.font()
        f.setBold(True)
        f.setPixelSize(15)
        for az, name in ((0, "N"), (45, "NE"), (90, "E"), (135, "SE"), (180, "S"), (225, "SO"),
                         (270, "O"), (315, "NO")):
            p.setPen(QPen(faint, 1))
            p.drawLine(c, pt(az, R))
            p.setPen(fg)
            p.setFont(f)
            q = pt(az, R + 22)
            p.drawText(QRectF(q.x() - 20, q.y() - 10, 40, 20), Qt.AlignCenter, name)
        for q, az, alt in self.rows:
            col = QColor(BODY_COLORS.get(q.key, fg.name()))
            above = alt >= 0
            p.setPen(QPen(col, 2 if above else 1.2, Qt.SolidLine if above else Qt.DashLine))
            p.drawLine(c, pt(az, R))
            g = pt(az, R * 0.82)
            p.setFont(sym_font(22))
            p.drawText(QRectF(g.x() - 16, g.y() - 14, 32, 28), Qt.AlignCenter, q.glyph)
        p.end()


class LocalMap(WorldMap):
    def __init__(self, paths: list):
        super().__init__()
        self.paths = paths

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = self.area()
        p.setClipRect(r)
        for key, glyph, pts in self.paths:
            p.setPen(QPen(QColor(BODY_COLORS.get(key, "#888888")), 1.8))
            prev = None
            for lat, lon in pts:
                cur = self.xy(lat, lon)
                if prev is not None and abs(cur.x() - prev.x()) < r.width() / 3:
                    p.drawLine(prev, cur)
                prev = cur
            mid = self.xy(*pts[min(len(pts) - 1, 14)])
            p.setFont(sym_font(14))
            p.drawText(QRectF(mid.x() + 3, mid.y() - 8, 24, 16), Qt.AlignLeft, glyph)
        p.end()


class LocalSpaceDialog(QDialog):
    def __init__(self, chart: Chart, subject, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Spazio Locale — {subject.name}")
        rows = local_space(chart)
        table = TableDialog("Spazio Locale", ["", "Punto", "Azimut (da Nord)", "Direzione",
                                              "Altezza", "Posizione zodiacale"], self)
        table.symbol_cols = (0,)
        table.setWindowFlags(Qt.Widget)
        winds = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O",
                 "ONO", "NO", "NNO"]
        table.fill([[q.glyph, q.name, f"{az:.2f}°", winds[int((az + 11.25) // 22.5) % 16],
                     f"{alt:+.2f}°", format_lon(q.lon)] for q, az, alt in rows],
                   "Altezza positiva: sopra l'orizzonte.")
        lmap = LocalMap([(q.key, q.glyph, direction_line(subject.lat, subject.lon, az))
                         for q, az, _alt in rows if q.key in BODY_COLORS])
        lmap.marker = (subject.lat, subject.lon)
        tabs = QTabWidget()
        tabs.addTab(CompassRose(rows), "Rosa dei venti")
        tabs.addTab(table, "Tabella")
        tabs.addTab(lmap, "Direzioni sulla mappa")
        lay = QVBoxLayout(self)
        lay.addWidget(tabs)
        lay.addWidget(QLabel("Linee continue: pianeta sopra l'orizzonte; tratteggiate: sotto. Sulla "
                             "mappa, la direzione verso cui si trova ogni pianeta partendo dalla "
                             "località del tema."))
        self.table = table.table


# ---------------------------------------------------------------------------
class HarmonicDialog(QDialog):
    def __init__(self, jd_birth: float | None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tema di armonica")
        self.jd_birth = jd_birth
        self.number = QSpinBox(minimum=2, maximum=360)
        self.number.setValue(5)
        self.classic = QRadioButton("Classica: Ascendente e Medio Cielo moltiplicati, senza case")
        self.housed = QRadioButton("Domificata: dodici case uguali dall'Ascendente di armonica")
        self.classic.setChecked(True)
        self.by_age = QCheckBox("Anno di armonica: usa l'anno di vita in corso alla data")
        self.date = QDateEdit(QDate.currentDate())
        self.date.setDisplayFormat("dd/MM/yyyy")
        self.date.setCalendarPopup(True)
        self.by_age.setEnabled(jd_birth is not None)
        form = QFormLayout()
        form.addRow("Numero di armonica", self.number)
        form.addRow(self.by_age, self.date)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Visualizza")
        bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.classic)
        lay.addWidget(self.housed)
        lay.addWidget(bb)
        self.by_age.toggled.connect(self.sync)
        self.date.dateChanged.connect(self.sync)
        self.sync()

    def sync(self, *_a) -> None:
        age = self.by_age.isChecked()
        self.date.setEnabled(age)
        self.number.setEnabled(not age)
        if age:
            d = self.date.date()
            from .astro import julian_day
            self.number.setValue(min(360, max(2, harmonic_of_age(
                self.jd_birth, julian_day(d.year(), d.month(), d.day(), 12, 0, 0.0)))))

    def method(self) -> str:
        return "classica" if self.classic.isChecked() else "domificata"


# ---------------------------------------------------------------------------
class SubjectPicker(QWidget):
    """Archivio, ricerca ed elenco: scelta di un soggetto."""

    def __init__(self, db, archive_id, exclude_id=None, on_pick=None):
        super().__init__()
        self.db, self.exclude_id, self.on_pick = db, exclude_id, on_pick
        self.archive = QComboBox()
        for aid, name, n in db.archives():
            self.archive.addItem(f"{name} ({n})", aid)
        self.archive.setCurrentIndex(max(self.archive.findData(archive_id), 0))
        self.search = QLineEdit(placeholderText="Cerca nome…", clearButtonEnabled=True)
        self.list = QListWidget()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        for w in (self.archive, self.search, self.list):
            lay.addWidget(w)
        self.archive.currentIndexChanged.connect(self.reload)
        self.search.textChanged.connect(self.reload)
        self.list.currentItemChanged.connect(self._changed)
        self.reload()

    def reload(self, *_a) -> None:
        self.list.clear()
        for s in self.db.subjects(self.archive.currentData(), self.search.text()):
            if s.id != self.exclude_id:
                it = QListWidgetItem(s.name)
                it.setData(Qt.UserRole, s)
                self.list.addItem(it)

    def _changed(self, it, _prev=None) -> None:
        if it is not None and self.on_pick:
            self.on_pick(it.data(Qt.UserRole))


class QuickCompareDialog(QDialog):
    """Comparazione Veloce: due grafici affiancati; i pianeti del secondo si
    portano uno alla volta sul primo per vedere dove cadono e che aspetti formano."""

    def __init__(self, db, first, chart_for, orbs: list[float], archive_id, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Comparazione Veloce — {first.name}")
        self.resize(1320, 760)
        self.chart_for, self.orbs = chart_for, orbs
        self.first, self.a = first, chart_for(first)
        self.second, self.b = None, None
        self.left, self.right = ChartWidget(), ChartWidget()
        self.picker = SubjectPicker(db, archive_id, first.id, self.set_second)
        self.picker.setMaximumWidth(230)
        self.buttons: dict[str, QPushButton] = {}
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Porta sul primo tema:"))
        for key in ASPECT_POINT_KEYS[:12]:
            p = self.a.point(key)
            b = QPushButton(p.glyph)
            b.setCheckable(True)
            b.setFont(sym_font(20))
            b.setFixedSize(44, 40)
            b.setToolTip(p.name)
            b.toggled.connect(self.refresh)
            self.buttons[key] = b
            bar.addWidget(b)
        every, none = QPushButton("Tutti"), QPushButton("Nessuno")
        every.clicked.connect(lambda: self.set_all(True))
        none.clicked.connect(lambda: self.set_all(False))
        bar.addWidget(every)
        bar.addWidget(none)
        bar.addStretch(1)
        self.info = QLabel()
        self.info.setWordWrap(True)
        row = QHBoxLayout()
        row.addWidget(self.picker)
        row.addWidget(self.left, 1)
        row.addWidget(self.right, 1)
        lay = QVBoxLayout(self)
        lay.addLayout(row, 1)
        lay.addLayout(bar)
        lay.addWidget(self.info)
        self.refresh()

    def set_all(self, on: bool) -> None:
        for b in self.buttons.values():
            b.blockSignals(True)
            b.setChecked(on)
            b.blockSignals(False)
        self.refresh()

    def set_second(self, subject) -> None:
        self.second, self.b = subject, self.chart_for(subject)
        self.refresh()

    def refresh(self, *_a) -> None:
        if self.b is None:
            self.left.set_chart(self.a, [self.first.name, self.first.date_text()])
            self.right.set_chart(None, [])
            self.info.setText("Scegli il secondo soggetto dall'elenco a sinistra.")
            return
        keys = [k for k, b in self.buttons.items() if b.isChecked()]
        sub = Chart(self.b.jd_ut, self.b.lat, self.b.lon, self.b.house_system,
                    [p for p in self.b.points if p.key in keys], self.b.cusps, self.b.asc,
                    self.b.mc)
        cross = synastry_aspects(self.a, sub, self.orbs) if keys else []
        self.left.set_chart(self.a, [self.first.name, self.first.date_text()],
                            sub if keys else None, cross)
        self.right.set_chart(self.b, [self.second.name, self.second.date_text()])
        self.info.setText("  ·  ".join(
            f"{x.p2.name} di {self.second.name.title()} {ASPECT_NAMES.get(x.key, x.name.lower())} "
            f"{x.p1.name} ({x.orb:.1f}°)" for x in sorted(cross, key=lambda x: x.orb)[:14])
            or "Clicca il simbolo di un pianeta per portarlo sul primo tema.")


# ---------------------------------------------------------------------------
class TransiScannerDialog(QDialog):
    """I pianeti di transito scorrono sul tema: avanti e indietro nel tempo."""
    STEPS = [("1 giorno", 1.0), ("1 settimana", 7.0), ("1 mese", 30.4375), ("6 ore", 0.25)]

    def __init__(self, chart: Chart, title: str, tz: str, lon: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Transi-Scanner — {title}")
        self.resize(900, 860)
        self.chart, self.title, self.tz, self.lon = chart, title, tz, lon
        t = dt.datetime.now()
        self.jd = local_to_jd(t.year, t.month, t.day, 12, 0, tz, lon)
        self.view = ChartWidget()
        self.step = QComboBox()
        for text, v in self.STEPS:
            self.step.addItem(text, v)
        self.orb = QDoubleSpinBox(minimum=0.5, maximum=5, decimals=1, singleStep=0.5, suffix="°")
        self.orb.setValue(1.0)
        back, fwd, today = QPushButton("◀  Indietro"), QPushButton("Avanti  ▶"), QPushButton("Oggi")
        for b in (back, fwd):
            b.setAutoRepeat(True)
            b.setAutoRepeatInterval(110)
        back.clicked.connect(lambda: self.move(-1))
        fwd.clicked.connect(lambda: self.move(+1))
        today.clicked.connect(lambda: self.move(0))
        self.date = QLabel()
        self.date.setStyleSheet("font-weight: 600;")
        self.active = QLabel()
        self.active.setWordWrap(True)
        row = QHBoxLayout()
        for w in (back, fwd, today, QLabel("  Passo"), self.step, QLabel("  Orbita"), self.orb):
            row.addWidget(w)
        row.addStretch(1)
        row.addWidget(self.date)
        lay = QVBoxLayout(self)
        lay.addWidget(self.view, 1)
        lay.addLayout(row)
        lay.addWidget(self.active)
        self.orb.valueChanged.connect(lambda: self.move(None))
        self._today = self.jd
        self.move(None)

    def move(self, direction) -> None:
        if direction == 0:
            self.jd = self._today
        elif direction:
            self.jd += direction * self.step.currentData()
        outer = compute_chart(self.jd, self.chart.lat, self.chart.lon)
        cross = cross_aspects(outer, self.chart, self.orb.value())
        when = format_jd(self.jd, self.tz, self.lon)
        self.view.set_chart(self.chart, [self.title, f"Transiti: {when}"], outer, cross)
        self.date.setText(when)
        self.active.setText("  ·  ".join(
            f"{a.p1.name} {ASPECT_GLYPHS[a.key]} {a.p2.name} {'><' if a.applying else '<>'} {a.orb:.1f}°"
            for a in sorted(cross, key=lambda a: a.orb) if a.p1.key != "luna") or "Nessun transito in orbita.")
        self.cross = cross


# ---------------------------------------------------------------------------
class AnalysisPlot(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(760, 380)
        self.times, self.curves, self.total, self.labels = [], [], [], []
        self.colors: list[str] = []
        self.ticks: list[tuple[float, str]] = []

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        fg = self.palette().windowText().color()
        r = QRectF(self.rect()).adjusted(40, 10, -12, -24)
        p.setPen(QPen(fg, 1))
        p.drawRect(r)
        if not self.times:
            p.drawText(r, Qt.AlignCenter, "Aggiungi uno o più transiti per vedere le curve.")
            return
        top = max(1.0, max(max(abs(v) for v in c) for c in self.curves + [self.total]))
        X = lambda t: r.left() + r.width() * (t - self.times[0]) / (self.times[-1] - self.times[0])
        Y = lambda v: r.center().y() - v / top * r.height() / 2 * 0.94
        faint = QColor(fg)
        faint.setAlpha(60)
        p.setPen(QPen(faint, 1))
        p.drawLine(QPointF(r.left(), Y(0)), QPointF(r.right(), Y(0)))
        f = p.font()
        f.setPixelSize(10)
        p.setFont(f)
        for t, name in self.ticks:
            p.setPen(QPen(faint, 1))
            p.drawLine(QPointF(X(t), r.top()), QPointF(X(t), r.bottom()))
            p.setPen(fg)
            p.drawText(QRectF(X(t) - 30, r.bottom() + 4, 60, 14), Qt.AlignCenter, name)
        for curve, color in zip(self.curves, self.colors):
            p.setPen(QPen(QColor(color), 1.4))
            for i in range(1, len(curve)):
                p.drawLine(QPointF(X(self.times[i - 1]), Y(curve[i - 1])),
                           QPointF(X(self.times[i]), Y(curve[i])))
        p.setPen(QPen(fg, 3))
        for i in range(1, len(self.total)):
            p.drawLine(QPointF(X(self.times[i - 1]), Y(self.total[i - 1])),
                       QPointF(X(self.times[i]), Y(self.total[i])))
        p.end()


class TransAnalysisDialog(QDialog):
    """Trans-Analysis: piu' transiti con un peso; la curva risultante indica i
    periodi in cui il loro effetto complessivo e' massimo."""
    PALETTE = ["#d0342c", "#1f6fd6", "#2e9e44", "#e0a800", "#7a1fa2", "#00a3a3", "#d6408a"]

    def __init__(self, chart: Chart, title: str, tz: str, lon: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Trans-Analysis — {title}")
        self.resize(900, 760)
        self.chart, self.tz, self.lon = chart, tz, lon
        self.items: list[dict] = []
        self.centre = QDateEdit(QDate.currentDate())
        self.centre.setDisplayFormat("dd/MM/yyyy")
        self.centre.setCalendarPopup(True)
        self.span = QSpinBox(minimum=2, maximum=60, suffix=" mesi")
        self.span.setValue(12)
        self.pick = QComboBox()
        self.pick.setMinimumWidth(300)
        self.weight = QSpinBox(minimum=-6, maximum=6)
        self.weight.setValue(3)
        self.orb = QDoubleSpinBox(minimum=0.5, maximum=8, decimals=1, singleStep=0.5, suffix="°")
        self.orb.setValue(3.0)
        add = QPushButton("Aggiungi")
        add.clicked.connect(self.add)
        rem = QPushButton("Togli il transito selezionato")
        rem.clicked.connect(self.remove)
        self.list = QListWidget()
        self.list.setMaximumHeight(150)
        self.plot = AnalysisPlot()
        self.result = QLabel()
        self.result.setWordWrap(True)
        top = QHBoxLayout()
        for w in (QLabel("Data centrale"), self.centre, QLabel("  Periodo"), self.span):
            top.addWidget(w)
        top.addStretch(1)
        row = QHBoxLayout()
        for w in (QLabel("Transito"), self.pick, QLabel(" Peso"), self.weight, QLabel(" Orbita"),
                  self.orb, add):
            row.addWidget(w)
        row.addStretch(1)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addLayout(row)
        lay.addWidget(self.list)
        lay.addWidget(rem)
        lay.addWidget(self.plot, 1)
        lay.addWidget(self.result)
        lay.addWidget(QLabel("Peso positivo se il transito favorisce l'evento cercato, negativo se "
                             "lo frena (da −6 a +6, al massimo sette transiti). Linea spessa: "
                             "risultante."))
        self.centre.dateChanged.connect(self.reload_candidates)
        self.span.valueChanged.connect(self.redraw)
        self.reload_candidates()

    def jd_centre(self) -> float:
        d = self.centre.date()
        return local_to_jd(d.year(), d.month(), d.day(), 12, 0, self.tz, self.lon)

    def label(self, item) -> str:
        t, a, n = item
        return f"{BODY_INFO[t][0]} {ASPECT_NAMES[a]} {self.chart.point(n).name}"

    def reload_candidates(self, *_a) -> None:
        self.pick.clear()
        for t, a, n, dev in transit_candidates(self.chart, self.jd_centre(), 6.0):
            self.pick.addItem(f"{self.label((t, a, n))}   (ora a {dev:.1f}°)", (t, a, n))
        self.redraw()

    def add(self) -> None:
        item = self.pick.currentData()
        if item is None or len(self.items) >= 7 or self.weight.value() == 0:
            return
        if any(it["item"] == item for it in self.items):
            return
        self.items.append(dict(item=item, orb=self.orb.value(), weight=self.weight.value()))
        self.redraw()

    def remove(self) -> None:
        r = self.list.currentRow()
        if 0 <= r < len(self.items):
            del self.items[r]
            self.redraw()

    def redraw(self, *_a) -> None:
        self.list.clear()
        for it, color in zip(self.items, self.PALETTE):
            row = QListWidgetItem(f"■  {self.label(it['item'])}   peso {it['weight']:+d}   "
                                  f"orbita {it['orb']:g}°")
            row.setForeground(QColor(color))
            self.list.addItem(row)
        half = self.span.value() * 30.4375 / 2
        jd0, jd1 = self.jd_centre() - half, self.jd_centre() + half
        if not self.items:
            self.plot.times = []
            self.result.setText("")
            self.plot.update()
            return
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            times, curves, total = analysis_curves(self.chart, self.items, jd0, jd1,
                                                   max(1.0, (jd1 - jd0) / 400))
        finally:
            QGuiApplication.restoreOverrideCursor()
        self.plot.times, self.plot.curves, self.plot.total = times, curves, total
        self.plot.colors = self.PALETTE[:len(curves)]
        n = 6
        self.plot.ticks = [(jd0 + (jd1 - jd0) * i / n,
                            format_jd(jd0 + (jd1 - jd0) * i / n, self.tz, self.lon, False)[3:])
                           for i in range(n + 1)]
        i = max(range(len(total)), key=lambda k: total[k])
        self.result.setText(
            f"<b>Massimo della risultante: {format_jd(times[i], self.tz, self.lon, False)}</b> "
            f"(valore {total[i]:.1f})" if total[i] > 0 else
            "La risultante non è mai positiva nel periodo.")
        self.peak = times[i]
        self.plot.update()


# ---------------------------------------------------------------------------
class MoveSubjectsDialog(QDialog):
    """Travaso e frazionamento: sposta o copia piu' soggetti in un altro archivio."""

    def __init__(self, db, archive_id, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sposta o copia più soggetti")
        self.resize(480, 640)
        self.db, self.source = db, archive_id
        self.done_count = 0
        self.list = QListWidget()
        for s in db.subjects(archive_id):
            it = QListWidgetItem(f"{s.name}   ({s.date_text()})")
            it.setData(Qt.UserRole, s)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked)
            self.list.addItem(it)
        self.dest = QComboBox()
        for aid, name, _n in db.archives():
            if aid != archive_id:
                self.dest.addItem(name, aid)
        self.move = QRadioButton("Sposta (li toglie da questo archivio)")
        self.copy = QRadioButton("Copia (restano anche qui)")
        self.copy.setChecked(True)
        every, none = QPushButton("Seleziona tutti"), QPushButton("Nessuno")
        every.clicked.connect(lambda: self.check(Qt.Checked))
        none.clicked.connect(lambda: self.check(Qt.Unchecked))
        row = QHBoxLayout()
        row.addWidget(every)
        row.addWidget(none)
        row.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Esegui")
        bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        bb.button(QDialogButtonBox.Ok).setEnabled(self.dest.count() > 0)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow("Archivio di destinazione", self.dest)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Spunta i soggetti:"))
        lay.addWidget(self.list, 1)
        lay.addLayout(row)
        lay.addLayout(form)
        lay.addWidget(self.copy)
        lay.addWidget(self.move)
        if self.dest.count() == 0:
            lay.addWidget(QLabel("Non ci sono altri archivi: creane uno dal menu File."))
        lay.addWidget(bb)

    def check(self, state) -> None:
        for i in range(self.list.count()):
            self.list.item(i).setCheckState(state)

    def accept(self) -> None:
        dest = self.dest.currentData()
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.checkState() == Qt.Checked:
                s = it.data(Qt.UserRole)
                if self.move.isChecked():
                    s.archive_id = dest
                    self.db.save_subject(s, commit=False)
                else:
                    self.db.copy_subject(s, dest)
                self.done_count += 1
        self.db.con.commit()
        super().accept()
