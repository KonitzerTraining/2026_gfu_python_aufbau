"""Dynamische Seiten mit Playwright: Seite im echten Browser rendern lassen.

Die Seite ``/live/`` des Übungsservers lädt ihre Beiträge erst per JavaScript nach –
mit requests sieht man nur ein leeres Gerüst. Playwright steuert einen Chromium-Browser
ohne Fenster („headless“), wartet auf die Inhalte, klickt und scrollt.

Einmalig nach ``pip install playwright``:  ``python -m playwright install chromium``
→ Handbuch 6.2 „Playwright einrichten“
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import Page, sync_playwright


def beitraege_der_seite(seite: Page) -> list[dict]:
    """Liest alle sichtbaren Beiträge aus dem gerenderten DOM. → Handbuch 6.3"""
    return seite.locator("article.beitrag").evaluate_all("""
        artikel => artikel.map(a => ({
            id: Number(a.dataset.id),
            autor: a.querySelector('.autor').textContent,
            zeit: a.querySelector('time').getAttribute('datetime'),
            text: a.querySelector('.text').textContent,
        }))
    """)


def alles_nachladen(seite: Page, max_runden: int = 50) -> int:
    """Klickt „Mehr laden“, bis der Knopf verschwindet. → Handbuch 6.4 „Scrollen und klicken“

    Playwright wartet bei ``click()`` selbst, bis der Knopf sichtbar und klickbar ist.
    Danach warten wir, bis mehr Beiträge im DOM stehen als vorher.
    """
    knopf = seite.locator("#mehr")
    for _ in range(max_runden):
        if not knopf.is_visible():
            break
        vorher = seite.locator("article.beitrag").count()
        knopf.click()
        seite.wait_for_function(
            "n => document.querySelectorAll('article.beitrag').length > n "
            "|| document.querySelector('#mehr').hidden", arg=vorher)
    return seite.locator("article.beitrag").count()


def per_scrollen_nachladen(seite: Page, max_runden: int = 50) -> int:
    """Endlos-Scrollen: ans Ende scrollen, warten, wiederholen, bis nichts mehr kommt."""
    anzahl = seite.locator("article.beitrag").count()
    for _ in range(max_runden):
        seite.mouse.wheel(0, 20_000)
        try:
            seite.wait_for_function(
                "n => document.querySelectorAll('article.beitrag').length > n", arg=anzahl,
                timeout=3_000)
        except Exception:   # Zeitüberschreitung: es kommt nichts mehr nach
            break
        anzahl = seite.locator("article.beitrag").count()
    return anzahl


def sichern(seite: Page, ordner: Path, name: str) -> dict:
    """Screenshot, HTML-Abzug und Prüfsummen mit Zeitstempel ablegen.

    → Handbuch 6.5 „Ergebnisse sichern“
    """
    ordner.mkdir(parents=True, exist_ok=True)
    bild = ordner / f"{name}.png"
    html = ordner / f"{name}.html"
    seite.screenshot(path=str(bild), full_page=True)
    html.write_text(seite.content(), encoding="utf-8")
    protokoll = {
        "url": seite.url,
        "titel": seite.title(),
        "gesichert_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dateien": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (bild, html)
        },
    }
    (ordner / f"{name}.json").write_text(json.dumps(protokoll, indent=2, ensure_ascii=False),
                                         encoding="utf-8")
    return protokoll


def live_seite_auslesen(basis_url: str, *, sicherung: Path | None = None,
                        scrollen: bool = False) -> list[dict]:
    """Gesamter Ablauf: Browser starten, Seite öffnen, nachladen, auslesen, optional sichern."""
    with sync_playwright() as p:
        browser = p.chromium.launch()                       # headless=True ist Standard
        seite = browser.new_page(viewport={"width": 1280, "height": 900}, locale="de-DE",
                                 timezone_id="Europe/Berlin")
        seite.goto(f"{basis_url}/live/")
        seite.wait_for_selector("article.beitrag")          # warten, bis das JS geliefert hat
        if scrollen:
            per_scrollen_nachladen(seite)
        else:
            alles_nachladen(seite)
        beitraege = beitraege_der_seite(seite)
        if sicherung:
            sichern(seite, sicherung, "live")
        browser.close()
    return beitraege
