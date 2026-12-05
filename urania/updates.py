"""Controllo di nuove versioni: chiede a GitHub qual e' l'ultima release pubblicata.

E' una sola richiesta in sola lettura; non parte nessun dato dell'archivio.
"""
import json

from PySide6.QtCore import QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

API = "https://api.github.com/repos/petrelliandrea/Urania/releases/latest"
PAGE = "https://github.com/petrelliandrea/Urania/releases/latest"


def newer(remote: str, local: str) -> bool:
    """True se `remote` ("v1.2.0" o "1.2.0") e' una versione successiva a `local`."""
    try:
        a, b = (tuple(int(x) for x in v.strip().lstrip("v").split(".")) for v in (remote, local))
    except ValueError:                 # etichetta non numerica: non e' un aggiornamento
        return False
    return a > b


def check(manager: QNetworkAccessManager, done) -> None:
    """Chiama done(etichetta) con l'ultima release, o done(None) se non si riesce a saperlo."""
    request = QNetworkRequest(QUrl(API))
    request.setRawHeader(b"User-Agent", b"Urania")     # GitHub rifiuta le richieste anonime
    request.setTransferTimeout(8000)
    reply = manager.get(request)

    def finished():
        tag = None
        if reply.error() == QNetworkReply.NoError:
            try:
                tag = str(json.loads(bytes(reply.readAll()))["tag_name"])
            except (ValueError, KeyError, TypeError):
                pass
        reply.deleteLater()
        done(tag)

    reply.finished.connect(finished)
