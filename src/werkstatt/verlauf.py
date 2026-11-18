"""SQLite in der Praxis: einen Browserverlauf untersuchen.

Chrome, Edge und andere Chromium-Browser speichern den Verlauf in einer SQLite-Datei
namens ``History``. Wir erzeugen eine **fiktive** Datei mit demselben Aufbau
(Tabellen ``urls`` und ``visits``) und üben daran Öffnen, Erkunden, Abfragen und Export.

    python -m werkstatt.verlauf daten/History       # Beispieldatei erzeugen
"""

from __future__ import annotations

import csv
import random
import shutil
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from werkstatt.zeit import BERLIN, UTC, WEBKIT_VERSATZ_S, nach_mac, nach_webkit

# ---------------------------------------------------------------------------
# Beispieldaten erzeugen → Handbuch 9.1 „Der Browserverlauf als Übungsobjekt“
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE meta(key LONGVARCHAR NOT NULL UNIQUE PRIMARY KEY, value LONGVARCHAR);
CREATE TABLE urls(
    id INTEGER PRIMARY KEY AUTOINCREMENT, url LONGVARCHAR, title LONGVARCHAR,
    visit_count INTEGER DEFAULT 0 NOT NULL, typed_count INTEGER DEFAULT 0 NOT NULL,
    last_visit_time INTEGER NOT NULL, hidden INTEGER DEFAULT 0 NOT NULL);
CREATE TABLE visits(
    id INTEGER PRIMARY KEY AUTOINCREMENT, url INTEGER NOT NULL, visit_time INTEGER NOT NULL,
    from_visit INTEGER, transition INTEGER DEFAULT 0 NOT NULL,
    visit_duration INTEGER DEFAULT 0 NOT NULL);
CREATE TABLE keyword_search_terms(
    keyword_id INTEGER NOT NULL, url_id INTEGER NOT NULL, term LONGVARCHAR NOT NULL,
    normalized_term LONGVARCHAR NOT NULL);
CREATE INDEX visits_url_index ON visits (url);
"""

_SEITEN = [
    ("https://forum.musterstadt.example/forum/", "Forum – Stadtgespräch Musterstadt"),
    ("https://forum.musterstadt.example/forum/thema/2", "Tierheim Pfotenglück braucht Hilfe"),
    ("https://forum.musterstadt.example/forum/thema/4", "Hochwasser – Hilfe für Betroffene"),
    ("https://forum.musterstadt.example/forum/mitglied/spendensammler_mz", "spendensammler_mz"),
    ("https://onlinebank.example/login", "Onlinebanking – Anmeldung"),
    ("https://onlinebank.example/ueberweisung", "Überweisung"),
    ("https://mail.example.com/posteingang", "Posteingang"),
    ("https://nachrichten.example.net/lokales", "Lokales – Nachrichten"),
    ("https://wetter.example.org/musterstadt", "Wetter Musterstadt"),
    ("https://kleinanzeigen.example/tiere", "Kleinanzeigen – Tiere"),
]
_SUCHEN = ["tierheim pfotenglück musterstadt", "spendenkonto prüfen", "iban prüfen",
           "hochwasser musterstadt hilfe", "wetter musterstadt"]


def beispiel_verlauf_erzeugen(pfad: str | Path, startwert: int = 2026) -> Path:
    """Fiktive Chrome-History mit rund 300 Besuchen vom 20.03. bis 05.04.2026."""
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.unlink(missing_ok=True)
    zufall = random.Random(startwert)
    verbindung = sqlite3.connect(pfad)
    with verbindung:
        verbindung.executescript(_SCHEMA)
        verbindung.execute("INSERT INTO meta VALUES ('version', '70')")
        such_urls = [(f"https://suche.example/?q={s.replace(' ', '+')}", f"{s} – Suche")
                     for s in _SUCHEN]
        alle = _SEITEN + such_urls
        for url, titel in alle:
            verbindung.execute(
                "INSERT INTO urls(url, title, last_visit_time) VALUES (?, ?, 0)", (url, titel))
        beginn = datetime(2026, 3, 20, 7, 0, tzinfo=UTC)
        for _ in range(300):
            url_id = zufall.choices(range(1, len(alle) + 1),
                                    weights=[8, 6, 5, 3, 4, 2, 6, 4, 3, 2] + [1] * len(such_urls))[0]
            zeit = beginn + timedelta(seconds=zufall.randrange(0, 16 * 24 * 3600))
            verbindung.execute(
                "INSERT INTO visits(url, visit_time, transition, visit_duration) VALUES (?,?,?,?)",
                (url_id, nach_webkit(zeit), zufall.choice([0, 1, 805306368]),
                 zufall.randrange(2, 600) * 1_000_000))
        # Zähler und letzte Besuchszeit wie im Original pflegen
        verbindung.execute("""
            UPDATE urls SET
              visit_count = (SELECT COUNT(*) FROM visits v WHERE v.url = urls.id),
              last_visit_time = COALESCE((SELECT MAX(visit_time) FROM visits v WHERE v.url = urls.id), 0),
              typed_count = id % 3""")
        for nummer, (url, _) in enumerate(such_urls, start=len(_SEITEN) + 1):
            begriff = _SUCHEN[nummer - len(_SEITEN) - 1]
            verbindung.execute("INSERT INTO keyword_search_terms VALUES (2, ?, ?, ?)",
                               (nummer, begriff, begriff.lower()))
    verbindung.close()
    return pfad


def beispiel_nachrichten_erzeugen(pfad: str | Path) -> Path:
    """Kleine fiktive Messenger-Datenbank mit Apple-Zeit (Sekunden seit 2001). → Handbuch 8.2"""
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.unlink(missing_ok=True)
    nachrichten = [
        ("helferherz24", "Hast du das Konto schon im Forum gepostet?", datetime(2026, 3, 28, 23, 50)),
        ("ich", "Ja, im Tierheim-Thema.", datetime(2026, 3, 29, 1, 59)),
        ("helferherz24", "Gut. Morgen noch ins Hochwasser-Thema.", datetime(2026, 3, 29, 3, 5)),
        ("ich", "Mache ich nach der Arbeit.", datetime(2026, 3, 29, 8, 30)),
    ]
    with closing(sqlite3.connect(pfad)) as verbindung, verbindung:
        verbindung.execute("CREATE TABLE nachrichten(id INTEGER PRIMARY KEY, absender TEXT, "
                           "text TEXT, datum REAL)")
        verbindung.executemany(
            "INSERT INTO nachrichten(absender, text, datum) VALUES (?, ?, ?)",
            [(a, t, nach_mac(d.replace(tzinfo=BERLIN))) for a, t, d in nachrichten])
    return pfad


# ---------------------------------------------------------------------------
# Sicher öffnen → Handbuch 9.2
# ---------------------------------------------------------------------------

def nur_lesend_oeffnen(pfad: str | Path) -> sqlite3.Connection:
    """Öffnet die Datei schreibgeschützt (URI-Modus ``mode=ro``).

    Ohne diesen Schalter legt ``sqlite3.connect`` eine **neue leere** Datenbank an, wenn
    der Pfad falsch ist – und kann eine vorhandene beim Lesen verändern (Journal, WAL).
    """
    pfad = Path(pfad).resolve()
    if not pfad.exists():
        raise FileNotFoundError(pfad)
    verbindung = sqlite3.connect(f"{pfad.as_uri()}?mode=ro", uri=True)
    verbindung.row_factory = sqlite3.Row      # Zeilen wie dicts ansprechen → Handbuch 9.4
    return verbindung


def als_kopie_oeffnen(pfad: str | Path, arbeitsordner: str | Path) -> sqlite3.Connection:
    """Erst kopieren (samt -wal/-shm, falls vorhanden), dann nur die Kopie öffnen."""
    quelle = Path(pfad)
    ziel_ordner = Path(arbeitsordner)
    ziel_ordner.mkdir(parents=True, exist_ok=True)
    for endung in ("", "-wal", "-shm"):
        teil = quelle.with_name(quelle.name + endung)
        if teil.exists():
            shutil.copy2(teil, ziel_ordner / teil.name)
    return nur_lesend_oeffnen(ziel_ordner / quelle.name)


# ---------------------------------------------------------------------------
# Erkunden → Handbuch 9.3
# ---------------------------------------------------------------------------

def tabellen(verbindung: sqlite3.Connection) -> list[str]:
    zeilen = verbindung.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
        "ORDER BY name")
    return [z["name"] for z in zeilen]


def spalten(verbindung: sqlite3.Connection, tabelle: str) -> list[tuple[str, str]]:
    """(Name, Typ) je Spalte. Tabellennamen lassen sich nicht als ?-Parameter übergeben,
    deshalb prüfen wir den Namen gegen die echte Tabellenliste."""
    if tabelle not in tabellen(verbindung):
        raise ValueError(f"Unbekannte Tabelle: {tabelle}")
    return [(z["name"], z["type"]) for z in verbindung.execute(f"PRAGMA table_info({tabelle})")]


def anzahl_zeilen(verbindung: sqlite3.Connection) -> dict[str, int]:
    return {t: verbindung.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in tabellen(verbindung)}


# ---------------------------------------------------------------------------
# Abfragen → Handbuch 9.5 und 9.6
# ---------------------------------------------------------------------------

# Zeitumrechnung direkt in SQL: µs seit 1601 → Sekunden seit 1970 → Text (UTC)
SQL_BESUCHE = f"""
SELECT v.id                                        AS besuch_id,
       datetime(v.visit_time / 1000000 - {WEBKIT_VERSATZ_S}, 'unixepoch') AS zeit_utc,
       v.visit_time                                AS webkit_zeit,
       u.url, u.title                              AS titel,
       v.visit_duration / 1000000                  AS dauer_s
FROM visits AS v
JOIN urls   AS u ON u.id = v.url
WHERE u.url LIKE :muster
  AND v.visit_time BETWEEN :von AND :bis
ORDER BY v.visit_time
"""


def besuche(verbindung: sqlite3.Connection, url_enthaelt: str = "",
            von: datetime | None = None, bis: datetime | None = None) -> list[dict]:
    """Besuche mit Seitentitel, gefiltert nach URL-Teil und Zeitraum.

    Werte immer als Parameter übergeben (``:muster``), nie per f-String in den
    SQL-Text kleben – sonst drohen Fehler und SQL-Injection. → Handbuch 9.4
    """
    parameter = {
        "muster": f"%{url_enthaelt}%",
        "von": nach_webkit(von) if von else 0,
        "bis": nach_webkit(bis) if bis else 2**62,
    }
    return [dict(z) for z in verbindung.execute(SQL_BESUCHE, parameter)]


def meistbesucht(verbindung: sqlite3.Connection, anzahl: int = 5) -> list[dict]:
    sql = """SELECT u.url, u.title AS titel, COUNT(v.id) AS besuche
             FROM urls u JOIN visits v ON v.url = u.id
             GROUP BY u.id ORDER BY besuche DESC, u.url LIMIT ?"""
    return [dict(z) for z in verbindung.execute(sql, (anzahl,))]


def suchbegriffe(verbindung: sqlite3.Connection) -> list[dict]:
    sql = f"""SELECT k.term AS begriff,
                     datetime(u.last_visit_time / 1000000 - {WEBKIT_VERSATZ_S}, 'unixepoch') AS zuletzt_utc
              FROM keyword_search_terms k JOIN urls u ON u.id = k.url_id
              ORDER BY u.last_visit_time"""
    return [dict(z) for z in verbindung.execute(sql)]


# ---------------------------------------------------------------------------
# Export → Handbuch 9.7
# ---------------------------------------------------------------------------

def als_csv(zeilen: list[dict], pfad: str | Path) -> Path:
    """CSV mit Semikolon und BOM – so öffnet Excel die Datei auf deutschen Systemen korrekt."""
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if not zeilen:
        pfad.write_text("", encoding="utf-8-sig")
        return pfad
    with pfad.open("w", newline="", encoding="utf-8-sig") as datei:
        schreiber = csv.DictWriter(datei, fieldnames=list(zeilen[0]), delimiter=";")
        schreiber.writeheader()
        schreiber.writerows(zeilen)
    return pfad


if __name__ == "__main__":
    ziel = Path(sys.argv[1] if len(sys.argv) > 1 else "daten/History")
    print("Erzeugt:", beispiel_verlauf_erzeugen(ziel))
    print("Erzeugt:", beispiel_nachrichten_erzeugen(ziel.with_name("nachrichten.db")))
