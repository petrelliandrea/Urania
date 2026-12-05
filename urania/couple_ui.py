"""Finestra per la scelta del partner e del tipo di tema di coppia."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QRadioButton,
                               QVBoxLayout)

from .predict_ui import PlaceEdit

MODES = [("comparato", "Tema Comparato (sinastria, doppia ruota)"),
         ("hand", "Tema Integrato (R. Hand)"),
         ("spaziotempo", "Tema Integrato SpazioTempo")]


class CoupleDialog(QDialog):
    def __init__(self, db, first, tz: str, archive_id, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tema di coppia")
        self.resize(480, 600)
        self.db, self.first = db, first
        self.partner = None
        self.mode = "comparato"
        self.archive = QComboBox()
        for aid, name, n in db.archives():
            self.archive.addItem(f"{name} ({n})", aid)
        self.archive.setCurrentIndex(max(self.archive.findData(archive_id), 0))
        self.search = QLineEdit(placeholderText="Cerca nome…", clearButtonEnabled=True)
        self.list = QListWidget()
        self.radios = []
        for key, text in MODES:
            rb = QRadioButton(text)
            rb.setProperty("mode", key)
            self.radios.append(rb)
        self.radios[0].setChecked(True)
        self.place_edit = PlaceEdit(dict(name=first.place, country=first.country,
                                         lat=first.lat, lon=first.lon, tz_name=tz))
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
        lay.addWidget(QLabel("Secondo soggetto:"))
        lay.addWidget(self.search)
        lay.addWidget(self.list, 1)
        for rb in self.radios:
            lay.addWidget(rb)
        res = QFormLayout()
        res.addRow("Residenza comune", self.place_edit)
        lay.addLayout(res)
        self.hint = QLabel("La residenza serve solo per il Tema Integrato di R. Hand.")
        lay.addWidget(self.hint)
        lay.addWidget(self.bb)

        self.archive.currentIndexChanged.connect(self.reload)
        self.search.textChanged.connect(self.reload)
        self.list.currentItemChanged.connect(self.sync)
        self.list.itemDoubleClicked.connect(lambda _i: self.accept())
        for rb in self.radios:
            rb.toggled.connect(self.sync)
        self.reload()

    @property
    def place(self) -> dict:
        return self.place_edit.place

    def reload(self, *_args) -> None:
        self.list.clear()
        for s in self.db.subjects(self.archive.currentData(), self.search.text()):
            if s.id == self.first.id:
                continue
            it = QListWidgetItem(f"{s.name}   ({s.date_text()})")
            it.setData(Qt.UserRole, s)
            self.list.addItem(it)
        self.sync()

    def sync(self, *_args) -> None:
        self.mode = next(rb.property("mode") for rb in self.radios if rb.isChecked())
        self.place_edit.setEnabled(self.mode == "hand")
        self.bb.button(QDialogButtonBox.Ok).setEnabled(self.list.currentItem() is not None)

    def accept(self) -> None:
        it = self.list.currentItem()
        if it is None:
            return
        self.partner = it.data(Qt.UserRole)
        super().accept()
