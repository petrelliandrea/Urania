"""Ora legale italiana del 1944: Repubblica Sociale (Nord) e Regno del Sud.

Nel 1944 l'ora legale ebbe date diverse nelle due parti d'Italia:

    Sud   dal 2 aprile ore 2  al 17 settembre ore 3
    Nord  dal 3 aprile ore 2  al  2 ottobre   ore 3

Il database dei fusi IANA (Europe/Rome) ha una sola regola (3 aprile - 17
settembre), quindi nelle due finestre in cui Nord e Sud differiscono lo
scostamento viene stabilito qui. Date ed elenco delle province sono quelli
del programma originale (tabella Italia.cal), che per tutti gli altri giorni
dal 1894 al 2010 coincide con IANA, salvo il 15-16 settembre 1945.
"""
from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo

# capoluoghi "sociali" secondo il manuale dell'originale
NORTH_1944 = set("AO AT BG BL BO BS BZ CN CO CR FE FO GE GO IM LU MI MN MO MS NO PC PD "
                 "PN PR PT PV RA RE RO SO SP SV TN TO TS TV UD VA VC VE VI VR".split())
# province istituite in seguito, sul territorio di province dell'elenco
NORTH_1944 |= {"BI", "VB", "LC", "LO", "MB", "RN", "FC"}

ITALIAN_ZONES = {"Europe/Rome", "Europe/Vatican", "Europe/San_Marino"}
_SIGLA = re.compile(r"\(([A-Za-z]{2})\)\s*$")


def province(place: str) -> str:
    """'Rivoli (TO)' -> 'TO'; stringa vuota se la sigla non c'e'."""
    m = _SIGLA.search(place or "")
    return m[1].upper() if m else ""


def is_north(place: str) -> bool:
    return province(place) in NORTH_1944


def utc_offset(tz_name: str, place: str, y: int, mo: int, d: int, h: int, mi: int
               ) -> tuple[float | None, str]:
    """Scostamento da UTC in ore e nota esplicativa (vuota nei casi ordinari)."""
    try:
        base = dt.datetime(y, mo, d, h, mi, tzinfo=ZoneInfo(tz_name)).utcoffset()
    except Exception:
        return None, ""
    off = base.total_seconds() / 3600.0
    if y == 1944 and tz_name in ITALIAN_ZONES:
        t = dt.datetime(y, mo, d, h, mi)
        first = dt.datetime(1944, 4, 2, 2, 0) <= t < dt.datetime(1944, 4, 3, 2, 0)
        second = dt.datetime(1944, 9, 17, 2, 0) <= t < dt.datetime(1944, 10, 2, 3, 0)
        if first or second:
            sigla = province(place)
            if not sigla:
                return off, ("1944: Nord e Sud avevano ore diverse in questa data; "
                             "indicare la provincia tra parentesi, es. (TO)")
            if sigla in NORTH_1944:
                return (1.0 if first else 2.0), "Ora della Repubblica Sociale (Nord)"
            return (2.0 if first else 1.0), "Ora del Regno del Sud"
    if tz_name in ITALIAN_ZONES and (y, mo) == (1945, 9) and (
            dt.datetime(1945, 9, 15, 1, 0) <= dt.datetime(y, mo, d, h, mi)
            < dt.datetime(1945, 9, 17, 0, 0)):
        return off, ("15-16 settembre 1945: le fonti non concordano sulla fine dell'ora "
                     "legale. Qui +1; altri programmi usano +2.")
    return off, ""
