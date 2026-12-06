"""Punto di ingresso del programma impacchettato (PyInstaller).

    Urania.exe                       avvia il programma
    Urania.exe --autotest <file>     controlla che il pacchetto sia completo, scrive
                                     l'esito nel file indicato ed esce (0 = tutto bene)
"""
import sys


def autotest(report_path: str) -> int:
    lines, ok = [], True

    def check(name, fn):
        nonlocal ok
        try:
            lines.append(f"OK    {name}: {fn()}")
        except Exception as e:                     # il controllo deve elencare tutto, non fermarsi
            ok = False
            lines.append(f"ERRORE {name}: {type(e).__name__}: {e}")

    import os
    import tempfile
    from pathlib import Path

    def calcolo():
        from urania.astro import compute_chart, format_lon, julian_day
        c = compute_chart(julian_day(1964, 4, 19, 19, 55, 1.0), 45 + 28 / 60, 9.2, asteroids=True)
        assert format_lon(c.point("sole").lon) == "29°44' Ariete", "posizione del Sole inattesa"
        assert not c.missing, "effemeridi degli asteroidi mancanti"
        assert {"x", "y"} <= {p.key for p in c.points}, "X e Y di Morpurgo mancanti"
        return format_lon(c.asc)

    def localita():
        from urania import geo
        assert geo.available(), "archivio località mancante"
        return geo.search("torino")[0]["name"]

    def fusi():
        from urania.italy_time import utc_offset
        v = utc_offset("Europe/Rome", "Milano (MI)", 1974, 7, 15, 12, 0)[0]
        assert v == 2.0, f"ora legale inattesa: {v}"
        return v

    def stelle():
        from urania.analysis import star_catalog
        n = len(star_catalog())
        assert n > 100, "catalogo stelle mancante"
        return n

    def interfaccia():
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        import urania.app as app_module
        tmp = Path(tempfile.mkdtemp(prefix="urania_prova_"))
        app_module.QSettings = lambda *_a: QSettings(str(tmp / "p.ini"), QSettings.IniFormat)
        from urania.db import Database, Subject
        qt = QApplication.instance() or QApplication([])
        db = Database(tmp / "prova.db")
        db.save_subject(Subject(name="PROVA", year=1964, month=4, day=19, hour=19, minute=55,
                                lat=45.47, lon=9.2, place="Milano (MI)",
                                archive_id=db.archives()[0][0]))
        win = app_module.MainWindow(db)
        win.show()
        qt.processEvents()
        win.subject_list.setCurrentRow(0)
        qt.processEvents()
        win.chart_widget.export_pdf(str(tmp / "foglio.pdf"))
        size = (tmp / "foglio.pdf").stat().st_size
        assert size > 10000, "PDF vuoto"
        win.close()
        qt.processEvents()
        win.deleteLater()                 # chiusura ordinata, prima che finisca il programma
        qt.processEvents()
        db.con.close()
        return f"finestra aperta, PDF di {size} byte"

    def simboli():
        from PySide6.QtGui import QFont, QFontMetrics
        from urania.astro import ASPECT_GLYPHS
        from urania.chart_widget import URANIA_FONT
        fm = QFontMetrics(QFont(URANIA_FONT))
        for key in ("quint", "biq"):
            assert fm.inFontUcs4(ord(ASPECT_GLYPHS[key])), f"simbolo mancante: {key}"
        return "quintile e biquintile presenti"

    def licenze():
        from urania.geo import DATA_DIR
        names = ("LEGGIMI", "AGPL-3.0", "GPL-3.0", "LGPL-3.0", "Apache-2.0", "Python",
                 "SwissEphemeris", "Urania-MIT", "tzdata")
        for n in names:                # senza questi testi il programma non si puo' dare ad altri
            assert (DATA_DIR / "licenze" / f"{n}.txt").stat().st_size > 500, f"manca {n}.txt"
        agpl = (DATA_DIR / "licenze" / "AGPL-3.0.txt").read_text(encoding="utf-8")
        assert "GNU AFFERO GENERAL PUBLIC LICENSE" in agpl and "END OF TERMS" in agpl
        return f"{len(names)} file"

    def aggiornamenti():
        from PySide6.QtNetwork import QSslSocket
        from PySide6.QtWidgets import QApplication
        from urania import updates
        _qt = QApplication.instance() or QApplication([])
        assert updates.newer("v1.10.0", "1.9.3") and not updates.newer("v1.0.0", "1.0.0")
        assert updates.tag_of(updates.PAGE.replace("latest", "tag/v1.2.3")) == "v1.2.3"
        # senza collegamento cifrato il controllo delle nuove versioni non puo' funzionare
        assert QSslSocket.supportsSsl(), "collegamento cifrato (TLS) non disponibile"
        return f"collegamento cifrato {QSslSocket.activeBackend()}"

    for name, fn in (("calcolo e asteroidi", calcolo), ("archivio località", localita),
                     ("fusi orari", fusi), ("stelle fisse", stelle),
                     ("interfaccia ed esportazione", interfaccia),
                     ("simboli degli aspetti", simboli), ("licenze", licenze),
                     ("aggiornamenti", aggiornamenti)):
        check(name, fn)
    lines.append("ESITO: " + ("TUTTO BENE" if ok else "CI SONO ERRORI"))
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--autotest":
        sys.exit(autotest(sys.argv[2]))
    from urania.app import main
    sys.exit(main())
