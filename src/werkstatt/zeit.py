"""Zeitstempel umrechnen: Unix-Zeit, Browser- und App-Formate, Zeitzonen.

Grundregel: Intern immer mit **zeitzonenbewussten** ``datetime``-Objekten in UTC
rechnen, erst für die Anzeige in Ortszeit umwandeln. → Handbuch 8.3
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc
BERLIN = ZoneInfo("Europe/Berlin")

# Bezugspunkte („Epochen“) der verschiedenen Formate → Handbuch 8.2
UNIX_EPOCHE = datetime(1970, 1, 1, tzinfo=UTC)
WEBKIT_EPOCHE = datetime(1601, 1, 1, tzinfo=UTC)     # Chrome, Edge, WebKit: Mikrosekunden seit 1601
MAC_EPOCHE = datetime(2001, 1, 1, tzinfo=UTC)        # Apple „Absolute Time“ / Cocoa: Sekunden seit 2001

WEBKIT_VERSATZ_S = int((UNIX_EPOCHE - WEBKIT_EPOCHE).total_seconds())   # 11 644 473 600
MAC_VERSATZ_S = int((MAC_EPOCHE - UNIX_EPOCHE).total_seconds())          # 978 307 200


def aus_unix(wert: float, einheit: str = "s") -> datetime:
    """Unix-Zeitstempel in Sekunden, Millisekunden oder Mikrosekunden → datetime (UTC).

    → Handbuch 8.1 „Unix-Zeit in Sekunden, Millisekunden und Mikrosekunden“
    """
    teiler = {"s": 1, "ms": 1_000, "us": 1_000_000}[einheit]
    # Ganzzahlig über timedelta rechnen: genauer als fromtimestamp(wert / teiler)
    return UNIX_EPOCHE + timedelta(microseconds=int(wert) * (1_000_000 // teiler))


def einheit_raten(wert: int) -> str:
    """Grobe Faustregel über die Anzahl Stellen eines heutigen Zeitstempels.

    10 Stellen ≈ Sekunden, 13 ≈ Millisekunden, 16 ≈ Mikrosekunden (Jahre 2001–2286).
    Bei 17 Stellen handelt es sich oft um WebKit-Zeit. Immer am Ergebnis prüfen!
    """
    stellen = len(str(abs(int(wert))))
    if stellen <= 11:
        return "s"
    if stellen <= 14:
        return "ms"
    if stellen <= 16:
        return "us"
    return "webkit"


def aus_webkit(mikrosekunden: int) -> datetime:
    """Chrome/WebKit-Zeit (µs seit 01.01.1601 UTC) → datetime. → Handbuch 8.2"""
    return WEBKIT_EPOCHE + timedelta(microseconds=int(mikrosekunden))


def nach_webkit(zeitpunkt: datetime) -> int:
    return (zeitpunkt.astimezone(UTC) - WEBKIT_EPOCHE) // timedelta(microseconds=1)


def aus_mac(sekunden: float) -> datetime:
    """Apple Absolute Time (s seit 01.01.2001 UTC) → datetime. Kommastellen erlaubt."""
    return MAC_EPOCHE + timedelta(seconds=float(sekunden))


def nach_mac(zeitpunkt: datetime) -> float:
    return (zeitpunkt.astimezone(UTC) - MAC_EPOCHE).total_seconds()


def automatisch(wert: int) -> datetime:
    """Einheit raten und umrechnen – nur für die erste Sichtung unbekannter Daten."""
    einheit = einheit_raten(wert)
    return aus_webkit(wert) if einheit == "webkit" else aus_unix(wert, einheit)


def ortszeit(zeitpunkt: datetime, zone: str | ZoneInfo = BERLIN) -> datetime:
    """UTC → Ortszeit; Sommer- und Winterzeit erledigt zoneinfo. → Handbuch 8.3"""
    if zeitpunkt.tzinfo is None:
        raise ValueError("naives datetime: Zeitzone unbekannt – erst .replace(tzinfo=…) setzen")
    return zeitpunkt.astimezone(ZoneInfo(zone) if isinstance(zone, str) else zone)


def lokal_nach_utc(datum_text: str, format_: str = "%d.%m.%Y %H:%M",
                   zone: ZoneInfo = BERLIN) -> datetime:
    """Eine Ortszeit-Angabe aus Text (ohne Zone) nach UTC umrechnen.

    Achtung Sommerzeit: In der Nacht der Zeitumstellung im Herbst gibt es 02:30 Uhr
    zweimal. ``fold=0`` nimmt das erste (Sommerzeit), ``fold=1`` das zweite.
    → Handbuch 8.4 „Sommerzeit“
    """
    naiv = datetime.strptime(datum_text, format_)
    return naiv.replace(tzinfo=zone).astimezone(UTC)


def formatiert(zeitpunkt: datetime, zone: ZoneInfo = BERLIN) -> str:
    """Für Berichte: 29.03.2026 03:15:00 CEST (zoneinfo nennt die Zonen englisch: CET/CEST)"""
    return ortszeit(zeitpunkt, zone).strftime("%d.%m.%Y %H:%M:%S %Z")
