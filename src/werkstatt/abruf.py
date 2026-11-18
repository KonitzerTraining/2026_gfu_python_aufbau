"""Daten über HTTP-APIs abholen – mit requests.

Erst die einfachen Bausteine aus Kapitel 3 (eine Anfrage, JSON auslesen, in Objekte
überführen), dann der zuverlässige ``ApiClient`` aus Kapitel 4 mit Session,
API-Schlüssel, Paginierung, Rate-Limit, Retry mit Backoff und Logging.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone

import requests

log = logging.getLogger(__name__)

BENUTZERAGENT = "OSINT-Werkstatt/1.0 (Schulung Python Aufbau)"


# ---------------------------------------------------------------------------
# Kapitel 3 – eine Anfrage, eine Antwort
# ---------------------------------------------------------------------------

def beitrag_holen(basis_url: str, beitrag_id: int, api_schluessel: str) -> dict:
    """Holt einen einzelnen Beitrag als Dictionary.

    → Handbuch 3.2 „Anfrage und Antwort“
    """
    antwort = requests.get(
        f"{basis_url}/api/v1/beitraege/{beitrag_id}",
        headers={"X-API-Key": api_schluessel},   # → Handbuch 3.3 „Methoden, Statuscodes, Header“
        timeout=10,                              # nie ohne Timeout! → Handbuch 4.7
    )
    antwort.raise_for_status()                   # 4xx/5xx → requests.HTTPError
    return antwort.json()                        # JSON-Text → dict


@dataclass(frozen=True)
class Beitrag:
    """Ein Forenbeitrag als Python-Objekt statt als verschachteltes dict.

    → Handbuch 3.6 „Antworten in Python-Objekte überführen“
    """

    id: int
    thema_id: int
    autor: str
    zeit: datetime          # bereits umgerechnet, mit Zeitzone UTC
    text: str
    antworten: int = 0

    @classmethod
    def aus_json(cls, daten: dict) -> Beitrag:
        return cls(
            id=int(daten["id"]),
            thema_id=int(daten["thema_id"]),
            autor=daten["autor"],
            # Millisekunden → Sekunden; Zeitzone ausdrücklich UTC → Handbuch 8.1
            zeit=datetime.fromtimestamp(daten["zeit_ms"] / 1000, tz=timezone.utc),
            text=daten["text"],
            antworten=int(daten.get("antworten", 0)),   # fehlt das Feld, gilt 0
        )


# ---------------------------------------------------------------------------
# Kapitel 4 – zuverlässig abfragen
# ---------------------------------------------------------------------------

class AbrufFehler(Exception):
    """Eine Anfrage ist endgültig gescheitert (nach allen Wiederholungen)."""


WIEDERHOLBAR = {429, 500, 502, 503, 504}   # → Handbuch 4.6 „Retry mit Backoff“


class ApiClient:
    """Kleiner, robuster Client für die Forum-API.

    - eine ``requests.Session`` für alle Anfragen (Verbindungen werden wiederverwendet,
      Header gelten überall) → Handbuch 4.2 „Sessions“
    - API-Schlüssel im Header → Handbuch 4.1
    - Timeout bei jeder Anfrage, Wiederholung bei 429/5xx mit wachsender Pause
    """

    def __init__(self, basis_url: str, api_schluessel: str, *, timeout: float = 10,
                 max_versuche: int = 5, grundpause: float = 0.5,
                 session: requests.Session | None = None):
        self.basis_url = basis_url.rstrip("/")
        self.timeout = timeout
        self.max_versuche = max_versuche
        self.grundpause = grundpause
        self.session = session or requests.Session()
        self.session.headers.update({
            "X-API-Key": api_schluessel,
            "User-Agent": BENUTZERAGENT,
            "Accept": "application/json",
        })

    def __enter__(self) -> ApiClient:
        return self

    def __exit__(self, *_) -> None:
        self.session.close()

    def _pause(self, versuch: int, antwort: requests.Response | None) -> float:
        """Wie lange vor dem nächsten Versuch warten?

        Schickt der Server ``Retry-After``, gilt diese Angabe; sonst exponentielles
        Backoff: 0,5 s – 1 s – 2 s – 4 s … → Handbuch 4.6
        """
        if antwort is not None and "Retry-After" in antwort.headers:
            try:
                return float(antwort.headers["Retry-After"])
            except ValueError:
                pass
        return self.grundpause * 2 ** (versuch - 1)

    def anfrage(self, methode: str, pfad: str, **kwargs) -> requests.Response:
        """Eine Anfrage mit Timeout, Wiederholungen und Logging.

        → Handbuch 4.7 „Fehlerbehandlung und Logging“
        """
        url = f"{self.basis_url}{pfad}"
        for versuch in range(1, self.max_versuche + 1):
            antwort = None
            try:
                antwort = self.session.request(methode, url, timeout=self.timeout, **kwargs)
            except (requests.ConnectionError, requests.Timeout) as fehler:
                log.warning("Versuch %d/%d: %s %s – %s", versuch, self.max_versuche,
                            methode, url, type(fehler).__name__)
            else:
                if antwort.status_code not in WIEDERHOLBAR:
                    antwort.raise_for_status()   # 4xx außer 429: Wiederholen hilft nicht
                    log.debug("%s %s → %d", methode, url, antwort.status_code)
                    return antwort
                log.warning("Versuch %d/%d: %s %s → %d", versuch, self.max_versuche,
                            methode, url, antwort.status_code)
            if versuch < self.max_versuche:
                pause = self._pause(versuch, antwort)
                log.info("Warte %.1f s vor dem nächsten Versuch", pause)
                time.sleep(pause)
        raise AbrufFehler(f"{methode} {url} nach {self.max_versuche} Versuchen gescheitert")

    def get_json(self, pfad: str, **params) -> dict | list:
        return self.anfrage("GET", pfad, params=params or None).json()

    # ----- Paginierung -----
    def alle_seiten(self, pfad: str = "/api/v1/beitraege", pro_seite: int = 20,
                    **params) -> Iterator[dict]:
        """Seite für Seite, bis die letzte erreicht ist. → Handbuch 4.3"""
        seite = 1
        while True:
            antwort = self.get_json(pfad, seite=seite, pro_seite=pro_seite, **params)
            yield from antwort["daten"]
            log.info("Seite %d von %d geholt", antwort["seite"], antwort["seiten"])
            if antwort["seite"] >= antwort["seiten"]:
                break
            seite += 1

    def alle_mit_cursor(self, pfad: str = "/api/v2/beitraege", limit: int = 25) -> Iterator[dict]:
        """Dem Cursor folgen, bis keiner mehr kommt. → Handbuch 4.4"""
        cursor = None
        while True:
            params = {"limit": limit}
            if cursor:
                params["cursor"] = cursor
            antwort = self.get_json(pfad, **params)
            yield from antwort["daten"]
            cursor = antwort.get("naechster_cursor")
            if not cursor:
                break

    def beitraege(self) -> list[Beitrag]:
        """Alle Beiträge als Objekte – das nutzt die Auswertungskette in Kapitel 12."""
        return [Beitrag.aus_json(d) for d in self.alle_mit_cursor()]

    def melden(self, beitrag_id: int, grund: str) -> dict:
        """POST mit JSON-Körper. → Handbuch 3.3"""
        return self.anfrage("POST", "/api/v1/meldungen",
                            json={"beitrag_id": beitrag_id, "grund": grund}).json()


def logging_einrichten(stufe: int = logging.INFO, datei: str | None = None) -> None:
    """Einheitliches Protokollformat für Skripte. → Handbuch 4.7"""
    logging.basicConfig(
        level=stufe,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        filename=datei,
    )
