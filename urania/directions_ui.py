"""Finestre per Tema Progresso e Direzioni."""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
                               QFormLayout, QHBoxLayout, QLabel, QPushButton, QRadioButton,
                               QSpinBox, QVBoxLayout)

from .astro import Chart
from .directions import (YEAR, primary_directions, secondary_directions,
                         symbolic_directions)
from .predict import format_jd
from .predict_ui import result_table, save_table, set_rows

KINDS = [("Direzioni Primarie (mondane, Placido)", "primarie"),
         ("Direzioni Secondarie", "secondarie"),
         ("Direzioni Secondarie della Luna", "luna"),
         ("Direzioni Simboliche (un grado = un anno)", "simboliche")]


def age_text(age: float) -> str:
    months = int(age * 12 + 1e-9)
    return f"{months // 12} anni {months % 12:02d} mesi"


class ProgressedDialog(QDialog):
    def __init__(self, natal, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tema Progresso")
        self.when = QDateEdit(QDate.currentDate())
        self.when.setDisplayFormat("dd/MM/yyyy")
        self.when.setCalendarPopup(True)
        self.mean = QRadioButton("Sole Medio")
        self.true = QRadioButton("Sole Vero (con Equazione del Tempo)")
        self.mean.setChecked(True)
        form = QFormLayout()
        form.addRow("Soggetto", QLabel(f"<b>{natal.name}</b>"))
        form.addRow("Tema progresso alla data", self.when)
        form.addRow("", self.mean)
        form.addRow("", self.true)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Visualizza")
        bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(QLabel("Un giorno dopo la nascita = un anno di vita. "
                             "Ora e località restano quelle di nascita."))
        lay.addWidget(bb)

    def date_parts(self) -> tuple[int, int, int]:
        d = self.when.date()
        return d.year(), d.month(), d.day()


class DirectionsDialog(QDialog):
    def __init__(self, natal, chart: Chart, tz: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Direzioni — {natal.name}")
        self.resize(720, 660)
        self.natal, self.chart, self.tz = natal, chart, tz
        self.kind = QComboBox()
        for text, key in KINDS:
            self.kind.addItem(text, key)
        age_now = max(0, int((dt.date.today().year - natal.year)))
        self.age0 = QSpinBox(minimum=0, maximum=150, suffix=" anni")
        self.age0.setValue(min(age_now, 150))
        self.span = QSpinBox(minimum=1, maximum=120, suffix=" anni")
        self.span.setValue(15)
        self.extended = QCheckBox("Primarie: includi anche Plutone e Medio Cielo")
        self.extended.setToolTip("Senza questa spunta le Direzioni Primarie non li considerano")
        go = QPushButton("Calcola")
        go.setDefault(True)
        go.clicked.connect(self.run)
        save = QPushButton("Salva…")
        save.clicked.connect(lambda: save_table(
            self, self.table, f"{self.kind.currentText()} - {natal.name}",
            f"Direzioni {natal.name.title()}.txt"))
        form = QFormLayout()
        form.addRow("Tipo", self.kind)
        form.addRow("Dall'età di", self.age0)
        form.addRow("Per", self.span)
        form.addRow("", self.extended)
        row = QHBoxLayout()
        row.addWidget(go)
        row.addWidget(save)
        row.addStretch(1)
        self.table = result_table(["Dirige", "", "Aspetto", "Su", "Data", "Età",
                                   "Transito del"])
        self.status = QLabel()
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addLayout(row)
        lay.addWidget(self.table, 1)
        lay.addWidget(self.status)
        self.kind.currentIndexChanged.connect(
            lambda: self.extended.setEnabled(self.kind.currentData() == "primarie"))

    def run(self) -> None:
        kind = self.kind.currentData()
        a0, a1 = self.age0.value(), self.age0.value() + self.span.value()
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if kind == "primarie":
                found = primary_directions(self.chart, a0, a1, self.extended.isChecked())
            elif kind == "simboliche":
                found = symbolic_directions(self.chart, a0, a1)
            else:
                found = secondary_directions(self.chart, a0, a1, moon=(kind == "luna"))
        finally:
            QGuiApplication.restoreOverrideCursor()
        jd0, lon = self.chart.jd_ut, self.natal.lon
        name = {p.key: p.name for p in self.chart.points}
        asp = {"cong": "Congiunzione", "sest": "Sestile", "quad": "Quadrato",
               "trig": "Trigono", "opp": "Opposizione"}
        rows = []
        for d in found:
            rows.append([
                name[d.pkey] + (" R" if d.retro else ""), d.glyph, asp[d.akey], name[d.skey],
                format_jd(jd0 + d.age * YEAR, self.tz, lon, False), age_text(d.age),
                format_jd(d.jd_transit, "", 0.0) + " GMT" if d.jd_transit else ""])
        set_rows(self.table, rows, symbol_cols=(1,))
        self.status.setText(f"{len(rows)} direzioni tra {a0} e {a1} anni di età.")
