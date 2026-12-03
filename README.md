# OSINT-Werkstatt · Python Aufbau

Kursprojekt zur zweitägigen Schulung **„Python Aufbau – Daten aus Web und APIs gewinnen, auswerten und speichern“** (Konitzer Training, Dezember 2026). Vorausgesetzt werden Datentypen, Funktionen, Klassen, Dateien, JSON, CSV und erste Schritte mit SQLAlchemy.

**Version 1.3** (03.12.2026) – passend zum Handbuch Version 1.3, das als [Python_Aufbau_Handbuch_v1.3.pdf](Python_Aufbau_Handbuch_v1.3.pdf) im Projekt liegt. Git-Tag `v1.3`, Änderungen in [CHANGELOG.md](CHANGELOG.md).

Der Code ist ausführlich kommentiert. Verweise wie `→ Handbuch 4.6 „Retry mit Backoff“` führen zum passenden Abschnitt im Handbuch.

## Das Fallbeispiel

Im (frei erfundenen) Stadtteilforum **„Stadtgespräch Musterstadt“** tauchen Spendenaufrufe für ein angebliches Tierheim und eine angebliche Flutopferhilfe auf. An Tag 1 holen wir die Beiträge über eine API und von Webseiten ab und ziehen Kontaktdaten heraus; an Tag 2 rechnen wir Zeitstempel um, untersuchen einen Browserverlauf, legen eine eigene Datensammlung an und werten mit pandas aus.

**Alle Daten sind fiktiv:** Pseudonyme, E-Mail-Adressen unter `example.org/.com/.net`, Rufnummern und IBANs mit gültiger Prüfziffer, aber erfundenen Bankleitzahlen (`00010000` …). Der Übungsserver läuft nur auf dem eigenen Rechner – geübt wird, ohne fremde Server zu belasten.

## Einrichten

Voraussetzung: Python 3.11 oder neuer (getestet mit 3.14).

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[test]"
python -m playwright install chromium
pytest -q                             # 82 Tests (6 davon nur mit PySide6)
```

Mit uv geht dasselbe schneller: `uv venv && uv pip install -e ".[test]"`.

## Starten

```bash
python -m werkstatt.testserver        # Terminal 1: Übungsserver auf http://127.0.0.1:8000
python beispiele/k03_erste_anfrage.py # Terminal 2: Beispiele je Kapitel
python gui/werkstatt_gui.py           # Oberfläche (pip install -e ".[gui]")
```

API-Schlüssel des Übungsservers: `schulung-2026` (Header `X-API-Key`). Rate-Limit: 5 Anfragen je Sekunde.

## Aufbau

```
├── src/werkstatt/        das Kursprojekt
│   ├── daten.py          fiktive Forumsdaten (immer dieselben)
│   ├── testserver.py     Übungsserver: Webseiten und JSON-API          Kapitel 3
│   ├── abruf.py          requests, ApiClient mit Backoff, Paginierung   Kapitel 3–4
│   ├── scraping.py       BeautifulSoup, robots.txt                       Kapitel 5
│   ├── browser.py        Playwright: rendern, klicken, sichern           Kapitel 6
│   ├── muster.py         reguläre Ausdrücke, IBAN-Prüfung                Kapitel 7
│   ├── zeit.py           Unix-, WebKit- und Apple-Zeit, Zeitzonen        Kapitel 8
│   ├── verlauf.py        SQLite: fiktiver Browserverlauf                 Kapitel 9
│   ├── sammlung.py       SQLAlchemy-2-Modelle                            Kapitel 10
│   ├── auswertung.py     pandas: bereinigen, verbinden, Excel            Kapitel 11
│   └── kette.py          Zusatz: alle Schritte in einem Durchlauf
├── beispiele/            kurze Skripte je Kapitel (k03_… bis k11_…), dazu demo_hashen und demo_urls
├── gui/                 Oberfläche mit PySide6 (Kapitel 12), Weitergabe (Kapitel 13)
├── werkzeuge/linkpruefer kleines „Fremdwerkzeug“ zum Installieren und Anpassen (Kapitel 2)
├── tests/                pytest
├── Uebungen.md           Übungen Ü1–Ü11
└── pyproject.toml
```

Erzeugte Dateien landen in `daten/`, `ergebnis/` und `sicherung/` (nicht im Repository).
