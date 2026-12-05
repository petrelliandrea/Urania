"""Schermata iniziale, guida rapida, copie di sicurezza e gestione degli errori."""
from __future__ import annotations

import datetime as dt
import shutil
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QGridLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout,
                               QWidget)

from .logo import logo_pixmap

GUIDE = """
<h2>Guida rapida</h2>
<ol>
<li><b>Inserire una persona</b>: pulsante <i>Nuovo soggetto</i>. Scrivi il nome, la data e
l'ora di nascita; nella casella <i>Località</i> scrivi le prime lettere del paese e
sceglilo dall'elenco. Poi <i>Registra</i>.</li>
<li><b>Vedere il tema</b>: clicca il nome nell'elenco a sinistra. Il grafico compare al
centro, le tabelle a destra.</li>
<li><b>Cercare una persona</b>: scrivi parte del nome nella casella <i>Cerca nome</i>.</li>
<li><b>Stampare</b>: pulsante <i>Stampa</i>, oppure <i>Salva PDF</i> per avere un file.</li>
<li><b>Coppia, rivoluzioni, transiti</b>: seleziona prima la persona, poi usa i pulsanti
in alto o i menu <i>Coppia</i> e <i>Previsioni</i>.</li>
<li><b>Tornare al tema di nascita</b>: clicca di nuovo il nome nell'elenco.</li>
</ol>
<p><b>Scritte piccole?</b> Menu <i>Visualizza &gt; Dimensione del testo</i>.</p>
<p><b>Pianeti troppo vicini nel grafico?</b> Ingrandiscilo con la rotella del mouse o con
il pulsante <i>+</i> in basso a destra, poi trascinalo per spostarti. <i>Intero</i>, o un
doppio clic, lo riporta com'era.</p>
<p><b>I tuoi dati sono al sicuro</b>: ogni giorno il programma ne salva una copia. Per
recuperarla: menu <i>File &gt; Ripristina una copia di sicurezza</i>.</p>
"""


class WelcomePage(QWidget):
    """Pagina mostrata quando nessun tema e' aperto: pochi pulsanti grandi."""
    action = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(132))
        logo.setAlignment(Qt.AlignCenter)
        title = QLabel("Urania")
        title.setAlignment(Qt.AlignCenter)
        self._sized = [(title, 2.9, True)]      # (widget, moltiplicatore del carattere, grassetto)
        self.hint = QLabel()
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setWordWrap(True)
        self._sized.append((self.hint, 1.4, False))
        grid = QGridLayout()
        grid.setSpacing(14)
        self.buttons = {}
        items = [("new", "Nuovo soggetto", "Inserisci i dati di nascita di una persona"),
                 ("now", "Tema di adesso", "Il cielo di questo momento"),
                 ("import", "Importa da Explorer", "Porta qui i tuoi vecchi archivi"),
                 ("guide", "Guida rapida", "Come si usa, in sei passi")]
        for i, (key, text, tip) in enumerate(items):
            b = QPushButton(f"{text}\n{tip}")
            b.setMinimumSize(280, 86)
            self._sized.append((b, 1.45, False))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.action.emit(k))
            grid.addWidget(b, i // 2, i % 2)
            self.buttons[key] = b
        lay = QVBoxLayout(self)
        lay.addStretch(2)
        lay.addWidget(logo)
        lay.addWidget(title)
        lay.addSpacing(6)
        lay.addWidget(self.hint)
        lay.addSpacing(18)
        row = QVBoxLayout()
        row.setAlignment(Qt.AlignHCenter)
        holder = QWidget()
        holder.setLayout(grid)
        holder.setMaximumWidth(640)
        self._holder = holder
        row.addWidget(holder)
        lay.addLayout(row)
        lay.addStretch(3)

    def apply_fonts(self, base_pt: float) -> None:
        """Caratteri della pagina, proporzionati alla dimensione del testo scelta."""
        for w, factor, bold in self._sized:
            f = QFont(w.font())
            f.setPointSizeF(base_pt * factor)
            f.setBold(bold)
            w.setFont(f)
        # i pulsanti si allargano quanto serve alla riga piu' lunga, con qualsiasi carattere
        wide = 280
        for b in self.buttons.values():
            fm = b.fontMetrics()
            wide = max(wide, max(fm.horizontalAdvance(line) for line in b.text().split("\n")) + 48)
        self._wide = wide
        self._cols = 0
        self._arrange()

    def _arrange(self) -> None:
        """Due colonne se c'e' posto, altrimenti una: la pagina non deve mai imporre
        una larghezza minima che impedisca di allargare i pannelli accanto."""
        wide = getattr(self, "_wide", 280)
        cols = 2 if wide <= 400 and self.width() >= wide * 2 + 80 else 1
        if cols == self._cols:
            return
        self._cols = cols
        grid = self._holder.layout()
        for i, b in enumerate(self.buttons.values()):
            grid.removeWidget(b)
            grid.addWidget(b, i // cols, i % cols)
            b.setMinimumWidth(min(wide, 260))
            b.setMinimumHeight(b.fontMetrics().height() * 2 + (22 if cols == 1 else 34))
        self._holder.setMaximumWidth(wide * cols + 60)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._arrange()

    def set_count(self, n: int) -> None:
        self.hint.setText(
            "Per cominciare inserisci una persona, oppure importa i tuoi archivi di Explorer."
            if n == 0 else
            "Per vedere un tema clicca un nome nell'elenco a sinistra.")


# --- copie di sicurezza ------------------------------------------------------
def backup_dir(db_path: Path) -> Path:
    d = Path(db_path).parent / "copie di sicurezza"
    d.mkdir(parents=True, exist_ok=True)
    return d


def daily_backup(db_path: Path, keep: int = 14) -> Path | None:
    """Copia l'archivio una volta al giorno e conserva le ultime `keep` copie."""
    db_path = Path(db_path)
    if not db_path.exists() or db_path.stat().st_size == 0:
        return None
    dest = backup_dir(db_path) / f"urania {dt.date.today():%Y-%m-%d}.db"
    if not dest.exists():
        shutil.copy2(db_path, dest)
    for old in sorted(backup_dir(db_path).glob("urania *.db"))[:-keep]:
        old.unlink(missing_ok=True)
    return dest


# --- errori imprevisti -------------------------------------------------------
def install_error_handler(log_path: Path) -> None:
    """Un errore imprevisto non chiude il programma: viene registrato e spiegato."""
    def handler(kind, value, tb) -> None:
        text = "".join(traceback.format_exception(kind, value, tb))
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"\n--- {dt.datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}")
        except OSError:
            pass
        sys.stderr.write(text)
        box = QMessageBox()
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Urania")
        box.setText("Qualcosa non ha funzionato, ma il programma resta aperto e i tuoi "
                    "dati sono al sicuro.")
        box.setInformativeText(f"Puoi riprovare. Se succede ancora, il dettaglio dell'errore "
                               f"è stato salvato in:\n{log_path}")
        box.setDetailedText(text)
        box.exec()
    sys.excepthook = handler
