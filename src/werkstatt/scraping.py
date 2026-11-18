"""Webseiten auslesen mit BeautifulSoup (statische Seiten).

Statisch heißt: Der Server schickt fertiges HTML, alle Inhalte stehen schon in der
Antwort. Für Seiten, die ihre Inhalte erst per JavaScript nachladen, siehe
``werkstatt.browser`` (Kapitel 6).
"""

from __future__ import annotations

import time
from datetime import datetime
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from werkstatt.abruf import BENUTZERAGENT


# ---------------------------------------------------------------------------
# Rahmen – erst fragen, dann laden → Handbuch 5.1
# ---------------------------------------------------------------------------

def robots_lesen(basis_url: str) -> RobotFileParser:
    """Lädt die robots.txt einer Website."""
    regeln = RobotFileParser(urljoin(basis_url, "/robots.txt"))
    regeln.read()
    return regeln


def darf_laden(regeln: RobotFileParser, url: str, agent: str = BENUTZERAGENT) -> bool:
    return regeln.can_fetch(agent, url)


class HoeflicherLader:
    """Lädt Seiten mit eigener Kennung, Pause zwischen den Anfragen und robots.txt-Prüfung."""

    def __init__(self, basis_url: str, pause: float | None = None):
        self.basis_url = basis_url
        self.session = requests.Session()
        self.session.headers["User-Agent"] = BENUTZERAGENT
        self.regeln = robots_lesen(basis_url)
        # Crawl-delay aus der robots.txt übernehmen, sonst 1 Sekunde
        self.pause = pause if pause is not None else (self.regeln.crawl_delay(BENUTZERAGENT) or 1.0)
        self._letzte = 0.0

    def __enter__(self) -> HoeflicherLader:
        return self

    def __exit__(self, *_) -> None:
        self.session.close()

    def laden(self, url: str) -> str:
        url = urljoin(self.basis_url, url)
        if not darf_laden(self.regeln, url):
            raise PermissionError(f"robots.txt verbietet: {url}")
        warten = self.pause - (time.monotonic() - self._letzte)
        if warten > 0:
            time.sleep(warten)
        antwort = self.session.get(url, timeout=10)
        self._letzte = time.monotonic()
        antwort.raise_for_status()
        antwort.encoding = antwort.encoding or "utf-8"
        return antwort.text


# ---------------------------------------------------------------------------
# HTML auslesen → Handbuch 5.2 bis 5.5
# ---------------------------------------------------------------------------

def suppe(html: str) -> BeautifulSoup:
    """HTML-Text → durchsuchbarer Baum. "html.parser" ist in Python schon eingebaut."""
    return BeautifulSoup(html, "html.parser")


def themen_auslesen(html: str, basis_url: str = "") -> list[dict]:
    """Themenliste der Übersichtsseite. → Handbuch 5.4 „Texte und Links extrahieren“"""
    ergebnis = []
    for eintrag in suppe(html).select("ul.themen > li"):     # CSS-Selektor → Handbuch 5.3
        link = eintrag.select_one("a")
        anzahl = eintrag.select_one(".anzahl").get_text(strip=True)   # "12 Beiträge"
        ergebnis.append({
            "titel": link.get_text(strip=True),
            "url": urljoin(basis_url, link["href"]),
            "beitraege": int(anzahl.split()[0]),
        })
    return ergebnis


def beitraege_auslesen(html: str) -> list[dict]:
    """Alle Beiträge einer Themenseite. → Handbuch 5.4"""
    ergebnis = []
    for artikel in suppe(html).select("article.beitrag"):
        zeit = artikel.select_one("time")
        antworten = artikel.select_one(".antworten")
        ergebnis.append({
            "id": int(artikel["data-id"]),                         # Attribut lesen
            "autor": artikel.select_one(".autor").get_text(strip=True),
            # maschinenlesbare Zeit steht im Attribut datetime, nicht im sichtbaren Text
            "zeit": datetime.fromisoformat(zeit["datetime"]),
            "text": artikel.select_one("p.text").get_text(" ", strip=True),
            "antworten": int(antworten.get_text().split()[0]) if antworten else 0,
        })
    return ergebnis


def naechste_seite(html: str, aktuelle_url: str) -> str | None:
    """Link „Weiter“ finden und zu einer vollständigen URL machen. → Handbuch 5.6"""
    weiter = suppe(html).select_one('nav.seiten a[rel="next"]')
    return urljoin(aktuelle_url, weiter["href"]) if weiter else None


def tabelle_auslesen(html: str, selektor: str = "table") -> list[dict]:
    """HTML-Tabelle → Liste von Dictionaries (Spaltenköpfe als Schlüssel).

    → Handbuch 5.5 „Tabellen auslesen“
    """
    tabelle = suppe(html).select_one(selektor)
    if tabelle is None:
        return []
    koepfe = [th.get_text(strip=True) for th in tabelle.select("thead th")]
    return [
        dict(zip(koepfe, (td.get_text(strip=True) for td in zeile.select("td"))))
        for zeile in tabelle.select("tbody tr")
    ]


def links_auslesen(html: str, basis_url: str) -> list[str]:
    """Alle Links einer Seite als vollständige URLs, ohne Doppelte."""
    gesehen: dict[str, None] = {}
    for a in suppe(html).find_all("a", href=True):
        gesehen[urljoin(basis_url, a["href"])] = None
    return list(gesehen)


def thema_komplett(lader: HoeflicherLader, thema_url: str) -> list[dict]:
    """Alle Seiten eines Themas nacheinander abarbeiten. → Handbuch 5.6"""
    alle: list[dict] = []
    url: str | None = thema_url
    while url:
        html = lader.laden(url)
        alle.extend(beitraege_auslesen(html))
        url = naechste_seite(html, url)
    return alle
