"""Logik der Oberfläche ohne Qt: Ablage, Prüfsummen, Protokoll, Aufrufe in werkstatt

Hier steht keine Fachlogik. Merkmale, Zeitumrechnung und Browserverlauf kommen
unverändert aus dem Paket ``werkstatt``. Neu ist nur, was eine Oberfläche für
Sachbearbeiter zusätzlich braucht:

- jeder Vorgang bekommt einen eigenen Ordner im Home-Verzeichnis,
- jede Ausgabedatei eine SHA-256-Prüfsumme (Datei ``SHA256SUMS`` je Vorgang),
- jeder Lauf ein Protokoll mit UTC-Zeiten, Benutzer, Rechner und Versionen.

Das Modul importiert kein Qt. Deshalb lässt es sich ohne Bildschirm testen
(``werkstatt_gui.py --selbsttest``) und bliebe bei einem anderen GUI-Framework
gleich. ``werkstatt`` muss importierbar sein: im Kursprojekt mit
``pip install -e .``, in der gebauten Fassung steckt es im Programmordner.
→ Handbuch 12
"""

from __future__ import annotations

import getpass
import hashlib
import logging
import os
import platform
import socket
import sys
import tempfile
import time
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import werkstatt
from werkstatt import muster, verlauf, zeit

WERKZEUG = "OSINT-Werkstatt"
VERSION = "1.0"
log = logging.getLogger("werkstatt.gui")


# ---------------------------------------------------------------------------
# Ablage
# ---------------------------------------------------------------------------

def ablage_wurzel() -> Path:
    """Wurzel aller Ausgaben: ``~/OSINT-Werkstatt`` (änderbar mit WERKSTATT_ABLAGE).

    Nicht neben dem Programm: Unter /opt oder C:\\Program Files fehlen normalen
    Benutzern die Schreibrechte. Das Home-Verzeichnis ist der sichere Ort.
    """
    standard = Path.home() / "OSINT-Werkstatt"
    return Path(os.environ.get("WERKSTATT_ABLAGE", standard))


def neuer_vorgang(art: str) -> Path:
    """Eigener Ordner je Vorgang, z. B. ``20261203T091530Z_verlauf``.

    Der Name beginnt mit dem UTC-Zeitpunkt: Die Ordner sortieren sich chronologisch,
    unabhängig von Sommerzeit und Zeitzone des Rechners. ``mkdir`` ohne ``exist_ok``
    verhindert, dass zwei Vorgänge in derselben Sekunde einen Ordner teilen.
    """
    stempel = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for nummer in range(1, 100):
        name = f"{stempel}_{art}" if nummer == 1 else f"{stempel}_{art}_{nummer}"
        try:
            ordner = ablage_wurzel() / name
            ordner.mkdir(parents=True)
            return ordner
        except FileExistsError:
            continue
    raise RuntimeError("Kein freier Vorgangsordner")


# ---------------------------------------------------------------------------
# Integrität
# ---------------------------------------------------------------------------

def sha256(pfad: str | Path) -> str:
    """SHA-256 einer Datei, blockweise gelesen (1 MiB), auch für große Dateien."""
    h = hashlib.sha256()
    with open(pfad, "rb") as datei:
        for block in iter(lambda: datei.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def pruefsummen_schreiben(ordner: Path) -> Path:
    """``SHA256SUMS`` für alle Dateien des Vorgangs, jede Summe auch ins Protokoll.

    Das Format ``<hash>  <pfad>`` ist das von ``sha256sum``. Wer den Ordner erhält,
    prüft ihn ohne dieses Programm mit ``sha256sum -c SHA256SUMS``.
    """
    ziel = ordner / "SHA256SUMS"
    zeilen = []
    for datei in sorted(p for p in ordner.rglob("*") if p.is_file() and p != ziel):
        summe = sha256(datei)
        rel = datei.relative_to(ordner).as_posix()
        zeilen.append(f"{summe}  {rel}")
        log.info("SHA-256 %s  %s", summe, rel)
    ziel.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    return ziel


# ---------------------------------------------------------------------------
# Protokoll
# ---------------------------------------------------------------------------

FORMAT = "%(asctime)sZ %(levelname)-7s %(name)s: %(message)s"


def protokoll_einrichten(*weitere: logging.Handler) -> Path:
    """Root-Logger: Logdatei in der Ablage plus weitere Handler (z. B. Textfeld).

    Am Root-Logger hängen, damit auch Meldungen aus werkstatt ankommen. Zeiten in
    UTC (``time.gmtime``) mit „Z“: Protokolle mehrerer Rechner bleiben vergleichbar.
    Eine Logdatei je Tag, angehängt statt überschrieben.
    """
    formatierer = logging.Formatter(FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
    formatierer.converter = time.gmtime
    wurzel = logging.getLogger()
    wurzel.setLevel(logging.INFO)
    ordner = ablage_wurzel() / "protokoll"
    ordner.mkdir(parents=True, exist_ok=True)
    datei = ordner / f"{datetime.now(timezone.utc):%Y-%m-%d}.log"
    for handler in (logging.FileHandler(datei, encoding="utf-8"), *weitere):
        handler.setFormatter(formatierer)
        wurzel.addHandler(handler)
    return datei


def kopf_protokollieren() -> None:
    """Wer, wo, womit: gehört an den Anfang jedes Laufs.

    In der gebauten Fassung (``sys.frozen``) zusätzlich der Hash der Programmdatei.
    Damit ist belegbar, mit welchem Stand ein Ergebnis entstanden ist.
    """
    log.info("%s %s (werkstatt %s), Python %s, %s", WERKZEUG, VERSION,
             werkstatt.__version__, platform.python_version(), platform.platform())
    log.info("Benutzer %s auf %s", getpass.getuser(), socket.gethostname())
    if getattr(sys, "frozen", False):
        log.info("Programmdatei %s  SHA-256 %s", sys.executable,
                 sha256(sys.executable))


# ---------------------------------------------------------------------------
# Vorgänge: rufen werkstatt auf und legen die Ergebnisse ab
# ---------------------------------------------------------------------------

def merkmale_suchen(text: str) -> list[dict]:
    """Merkmale aus ``werkstatt.muster`` als Liste von dicts für die Tabelle."""
    return [asdict(m) for m in muster.merkmale_finden(text)]


FORMATE = {
    "automatisch erkennen": None,
    "Unix-Zeit, Sekunden": lambda w: zeit.aus_unix(w, "s"),
    "Unix-Zeit, Millisekunden": lambda w: zeit.aus_unix(w, "ms"),
    "Unix-Zeit, Mikrosekunden": lambda w: zeit.aus_unix(w, "us"),
    "Chrome/WebKit (µs seit 1601)": zeit.aus_webkit,
    "Apple (s seit 2001)": zeit.aus_mac,
}


def zeiten_umrechnen(text: str, format_: str) -> list[dict]:
    """Je Zeile ein Zeitstempel → UTC und Ortszeit Berlin, über ``werkstatt.zeit``.

    Eine Zeile, die sich nicht umrechnen lässt, bricht nicht alles ab. Sie erscheint
    mit ``ok = False`` und dem Grund in der Spalte ``hinweis``.
    """
    zeilen = []
    for eingabe in (z.strip() for z in text.splitlines()):
        if not eingabe:
            continue
        zeile = {"eingabe": eingabe, "format": format_, "utc": "",
                 "ortszeit": "", "ok": False, "hinweis": ""}
        zeilen.append(zeile)
        try:
            wert = float(eingabe.replace(",", "."))
        except ValueError:
            zeile["hinweis"] = "keine Zahl"
            continue
        try:
            if FORMATE[format_] is None:
                zeile["format"] = f"automatisch: {zeit.einheit_raten(int(wert))}"
                zeitpunkt = zeit.automatisch(int(wert))
            else:
                zeitpunkt = FORMATE[format_](wert)
        except (ValueError, OverflowError):
            zeile["hinweis"] = "außerhalb des darstellbaren Zeitraums"
        else:
            zeile["utc"] = zeit.formatiert(zeitpunkt, zeit.UTC)
            zeile["ortszeit"] = zeit.formatiert(zeitpunkt)
            zeile["ok"] = True
    log.info("%d Zeitstempel umgerechnet (%s)", len(zeilen), format_)
    return zeilen


def vorgang_sichern(art: str, eingabe: str, zeilen: list[dict]) -> Path:
    """Eingabe und Ergebnistabelle in einem neuen Vorgangsordner ablegen.

    Die Eingabe gehört zur Dokumentation: Ohne sie ist nicht nachvollziehbar, woraus
    das Ergebnis stammt. Die CSV schreibt ``verlauf.als_csv`` (Semikolon, BOM).
    """
    ordner = neuer_vorgang(art)
    (ordner / "eingabe.txt").write_text(eingabe, encoding="utf-8")
    verlauf.als_csv(zeilen, ordner / f"{art}.csv")
    log.info("%d Zeilen gesichert in %s", len(zeilen), ordner)
    pruefsummen_schreiben(ordner)
    return ordner


def verlauf_auswerten(quelle: str | Path,
                      url_enthaelt: str = "") -> tuple[list[dict], dict, Path]:
    """Chromium-History auswerten, ohne die Quelle anzufassen.

    Hash der Quelle festhalten, nur eine Kopie schreibgeschützt öffnen
    (``verlauf.als_kopie_oeffnen``), Besuche abfragen, Ortszeit ergänzen, als CSV
    sichern, Hash der Quelle erneut bilden und vergleichen.
    """
    quelle = Path(quelle)
    if not quelle.is_file():
        raise FileNotFoundError(f"Datei nicht gefunden: {quelle}")
    ordner = neuer_vorgang("verlauf")
    vorher = sha256(quelle)
    log.info("Quelle %s  SHA-256 %s", quelle, vorher)
    with closing(verlauf.als_kopie_oeffnen(quelle, ordner / "kopie")) as db:
        anzahl = verlauf.anzahl_zeilen(db)
        if "visits" not in anzahl or "urls" not in anzahl:
            raise ValueError("Keine Chromium-History: Tabellen urls/visits fehlen")
        zeilen = verlauf.besuche(db, url_enthaelt)
    for z in zeilen:
        z["zeit_berlin"] = zeit.formatiert(zeit.aus_webkit(z["webkit_zeit"]))
    verlauf.als_csv(zeilen, ordner / "besuche.csv")
    if sha256(quelle) != vorher:
        log.warning("Quelle hat sich während der Auswertung verändert")
    log.info("%d Besuche (Filter %r) exportiert", len(zeilen), url_enthaelt)
    pruefsummen_schreiben(ordner)
    return zeilen, anzahl, ordner


# ---------------------------------------------------------------------------
# Selbsttest ohne Fenster (auch für die gebaute Fassung)
# ---------------------------------------------------------------------------

def selbsttest() -> int:
    """Alle Vorgänge einmal mit fiktiven Daten in einem Wegwerf-Ordner (0 = gut).

    Gedacht vor allem für die gebaute Fassung: Fehlt dort ein Modul, fällt das hier
    auf und nicht erst beim Sachbearbeiter.
    """
    fehler = 0

    def pruefe(name: str, bedingung: bool, info: str = "") -> None:
        nonlocal fehler
        print(f"{'OK  ' if bedingung else 'FEHL'} {name} {info}")
        fehler += not bedingung

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["WERKSTATT_ABLAGE"] = tmp
        protokoll_einrichten()
        kopf_protokollieren()

        text = ("Spenden an DE98370400440532013000 oder "
                "de89 3704 0044 0532 0130 00, Rückfragen 0221/7654321, "
                "hilfe-12@example.com, @kiezkater")
        funde = merkmale_suchen(text)
        arten = sorted(f["art"] for f in funde)
        pruefe("Merkmale", arten == ["email", "handle", "iban", "iban", "telefon"],
               str(arten))
        ordner = vorgang_sichern("merkmale", text, funde)
        summen = (ordner / "SHA256SUMS").read_text().count("\n")
        pruefe("Merkmale sichern", summen == 2)

        zeiten = zeiten_umrechnen("1774747800\n13419221400000000\nabc",
                                  "automatisch erkennen")
        pruefe("Zeitstempel", [z["ortszeit"] for z in zeiten[:2]]
               == ["29.03.2026 03:30:00 CEST"] * 2 and not zeiten[2]["ok"])

        history = verlauf.beispiel_verlauf_erzeugen(Path(tmp) / "q" / "History")
        zeilen, anzahl, _ = verlauf_auswerten(history, "forum")
        pruefe("Verlauf", anzahl.get("visits") == 300 and 0 < len(zeilen) < 300,
               f"{len(zeilen)} von {anzahl.get('visits')} Besuchen")

        # Handler schließen, bevor der Wegwerf-Ordner verschwindet (Logdatei)
        logging.shutdown()
        logging.getLogger().handlers.clear()
    print("Selbsttest Logik",
          "bestanden" if not fehler else f"mit {fehler} Fehler(n)")
    return 1 if fehler else 0
