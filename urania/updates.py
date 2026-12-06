"""Controllo di nuove versioni: chiede a GitHub qual e' l'ultima release pubblicata.

E' una sola richiesta in sola lettura; non parte nessun dato dell'archivio.
"""
from PySide6.QtCore import QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

# GitHub rimanda questo indirizzo a .../releases/tag/<etichetta dell'ultima release>.
# Si usa la pagina e non il servizio dati (api.github.com), che accetta solo 60
# richieste l'ora per indirizzo Internet: dietro una rete condivisa si esauriscono.
PAGE = "https://github.com/petrelliandrea/Urania/releases/latest"


def newer(remote: str, local: str) -> bool:
    """True se `remote` ("v1.2.0" o "1.2.0") e' una versione successiva a `local`."""
    try:
        a, b = (tuple(int(x) for x in v.strip().lstrip("v").split(".")) for v in (remote, local))
    except ValueError:                 # etichetta non numerica: non e' un aggiornamento
        return False
    return a > b


def tag_of(url: str) -> str | None:
    """Etichetta in fondo all'indirizzo di una release, None se l'indirizzo e' un altro."""
    _, found, tag = url.rpartition("/releases/tag/")
    return tag if found and tag else None


def check(manager: QNetworkAccessManager, done) -> None:
    """Chiama done(etichetta) con l'ultima release, o done(None) se non si riesce a saperlo."""
    request = QNetworkRequest(QUrl(PAGE))
    request.setRawHeader(b"User-Agent", b"Urania")
    request.setAttribute(QNetworkRequest.RedirectPolicyAttribute,
                         QNetworkRequest.NoLessSafeRedirectPolicy)
    request.setTransferTimeout(8000)
    reply = manager.head(request)      # basta l'indirizzo d'arrivo, non la pagina

    def finished():
        ok = reply.error() == QNetworkReply.NoError
        tag = tag_of(reply.url().toString()) if ok else None
        reply.deleteLater()
        done(tag)

    reply.finished.connect(finished)
