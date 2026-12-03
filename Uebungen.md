# Übungen · Python Aufbau

Jede Übung gehört zu einem Kapitel im Handbuch. **Basis** schafft jede und jeder in der vorgesehenen Zeit, **Vertiefung** ist für alle, die schneller sind. Die Lösungen stecken im Paket `werkstatt` (Verweise in Klammern) – erst selbst versuchen, dann nachsehen.

Vorbereitung für alle Übungen ab Ü2: Übungsserver in einem eigenen Terminal starten.

```bash
python -m werkstatt.testserver        # http://127.0.0.1:8000, API-Schlüssel schulung-2026
```

## Tag 1 · Daten aus dem Netz holen und auslesen

### Ü1 · Arbeitsumgebung (Kapitel 2, 20 Min.)

**Basis**

1. Virtuelle Umgebung `.venv` anlegen und aktivieren, das Kursprojekt mit `pip install -e ".[test]"` installieren.
2. `pytest -q` ausführen – alle Tests grün?
3. Den `linkpruefer` aus `werkzeuge/linkpruefer` editierbar installieren und gegen `http://127.0.0.1:8000/` und `http://127.0.0.1:8000/gibtsnicht` laufen lassen.

**Vertiefung**

4. Im `linkpruefer` die mit `ANPASSEN` markierten Stellen umsetzen: Option `--timeout` und eine eigene Kennung (User-Agent). Den Timeout prüfen Sie mit `linkpruefer --timeout 2 http://10.255.255.1/` – eine Adresse, die nie antwortet.
5. Dasselbe Projekt mit `uv` in einer zweiten Umgebung einrichten und die Zeit mit `pip` vergleichen.

### Ü2 · Erste Anfragen (Kapitel 3, 25 Min.)

**Basis**

1. Mit `requests` den Beitrag 42 holen und Autor, Zeitpunkt (`zeit_ms`) und Text ausgeben.
2. Dieselbe Anfrage ohne API-Schlüssel: Welcher Statuscode, welche Fehlermeldung?
3. `/api/v1/echo` mit den Parametern `q=tierheim` und `seite=2` aufrufen – einmal mit `params=`, einmal mit selbst gebauter URL. Was zeigt das Echo an Headern an?

**Vertiefung**

4. Eine Meldung per `POST /api/v1/meldungen` senden (`beitrag_id`, `grund`). Was steht im Header `Location`?
5. Die Antwort in ein `Beitrag`-Objekt überführen (`abruf.Beitrag.aus_json`). Wozu ist das besser als das dict?

### Ü3 · Alle Beiträge zuverlässig abholen (Kapitel 4, 40 Min.)

**Basis**

1. `beispiele/k04_naive_schleife.py` ausführen: An welcher Seite bricht es ab und warum?
2. Die Schleife so erweitern, dass sie bei 429 die Sekunden aus `Retry-After` wartet und es erneut versucht.
3. Alle 120 Beiträge über die Cursor-API `/api/v2/beitraege` abholen.

**Vertiefung**

4. `/api/v1/stoerung` antwortet zweimal mit 503: Wiederholung mit exponentiellem Backoff einbauen (Lösung: `ApiClient.anfrage`).
5. `/api/v1/langsam?sekunden=5` mit `timeout=2` aufrufen und die Ausnahme sauber behandeln und protokollieren (`logging`).

### Ü4 · Forum auslesen mit BeautifulSoup (Kapitel 5, 40 Min.)

**Basis**

1. `/robots.txt` lesen: Welche Bereiche sind gesperrt? Mit `urllib.robotparser` prüfen.
2. Auf `/forum/` alle Themen mit Titel, Link und Anzahl Beiträge auslesen.
3. Im Thema 2 alle Beiträge der ersten Seite als Liste von dicts (ID, Autor, Zeit, Text).

**Vertiefung**

4. Allen Seiten des Themas folgen (`rel="next"`) – mit einer Sekunde Pause zwischen den Anfragen.
5. Die Mitgliederliste (`/forum/mitglieder`) als Tabelle auslesen und nach Anzahl Beiträge sortieren.

### Ü5 · Dynamische Seite mit Playwright (Kapitel 6, 30 Min.)

**Basis**

1. `/live/` mit `requests` laden: Wie viele `article.beitrag` stehen im HTML?
2. Dieselbe Seite mit Playwright öffnen, auf den ersten Beitrag warten, Anzahl ausgeben.
3. So lange „Mehr laden“ klicken, bis alle 120 Beiträge da sind.

**Vertiefung**

4. Statt zu klicken ans Seitenende scrollen (Endlos-Scrollen).
5. Screenshot der ganzen Seite, HTML-Abzug und eine JSON-Datei mit SHA-256-Prüfsummen und Zeitstempel ablegen (`browser.sichern`).

### Ü6 · Merkmale mit regulären Ausdrücken (Kapitel 7, 45 Min.)

**Basis**

1. Ein Muster für E-Mail-Adressen mit benannten Gruppen `lokal` und `domain` schreiben und auf alle Beitragstexte anwenden.
2. Ein Muster für deutsche Rufnummern, das `030 1234567`, `0221/7654321`, `+49 30 1234567` und `0049 170 1234567` findet. Alle Treffer einheitlich als `+49…` ausgeben.
3. IBANs in allen Schreibweisen finden (mit Leerzeichen, klein geschrieben) und normalisieren.

**Vertiefung**

4. Die IBAN-Prüfziffer (Modulo 97) prüfen. Welche IBAN im Forum ist falsch – und was ist mit ihr passiert?
5. Handles (`@name`) finden, aber nicht den Teil vor dem `@` einer E-Mail-Adresse. Muster mit `re.VERBOSE` kommentieren.

## Tag 2 · Daten auswerten und speichern

### Ü7 · Zeitstempel (Kapitel 8, 25 Min.)

**Basis**

1. `1774747800`, `1774747800000` und `1774747800000000` in Ortszeit Berlin umrechnen.
2. Die WebKit-Zeit `13419221400000000` und die Apple-Zeit `796440600` umrechnen. Was fällt auf?
3. Warum liegen in den Forumsdaten zwischen 01:59 und 03:00 Uhr am 29.03.2026 keine Beiträge?

**Vertiefung**

4. `daten/nachrichten.db` (erzeugt mit `python -m werkstatt.verlauf`) auslesen und die Apple-Zeitstempel als Ortszeit ausgeben.

### Ü8 · Browserverlauf mit SQLite (Kapitel 9, 45 Min.)

**Basis**

1. `python -m werkstatt.verlauf` erzeugt `daten/History`. Die Datei schreibgeschützt öffnen und alle Tabellen mit Spalten auflisten.
2. Alle Besuche mit URL und Titel (JOIN `visits` – `urls`), nach Zeit sortiert, Zeit in SQL nach UTC umgerechnet.
3. Nur Besuche auf `onlinebank.example` am 29.03.2026 – Werte als Parameter übergeben.

**Vertiefung**

4. Die Suchbegriffe (`keyword_search_terms`) mit Zeitpunkt der letzten Suche ausgeben.
5. Ergebnis als CSV exportieren, das Excel ohne Umlautsalat öffnet.

### Ü9 · Eigene Sammlung mit SQLAlchemy (Kapitel 10, 40 Min.)

**Basis**

1. Modelle `Quelle`, `Beitrag`, `Merkmal` verstehen (`werkstatt/sammlung.py`) und eine leere Datenbank `ergebnis/sammlung.db` anlegen.
2. Alle Beiträge über die API holen, Merkmale suchen und speichern.
3. Die fünf häufigsten IBANs mit Anzahl Beiträge ausgeben.

**Vertiefung**

4. Zu einer IBAN alle Autoren und alle Beiträge ausgeben (über die Beziehung).
5. Einem Merkmal eine Notiz geben („Auskunft angefragt“) und prüfen, welches SQL SQLAlchemy dafür sendet (`echo=True`).

### Ü10 · Auswertung mit pandas (Kapitel 11, 45 Min.)

**Basis**

1. `python -m werkstatt.auswertung` erzeugt `daten/hinweise.csv` und `daten/bankauskunft.xlsx`. Die CSV mit richtigem Trennzeichen und Zeichensatz einlesen.
2. Bereinigen: Kanäle vereinheitlichen, IBANs normalisieren, Beträge als Zahl, Datum als Datum, Doppelte entfernen.
3. Mit der Bankauskunft zusammenführen. Zu welchem Konto fehlt die Auskunft?

**Vertiefung**

4. Je Konto: Anzahl Hinweise, Summe, erster und letzter Eingang – als Excel-Datei mit zwei Blättern.
5. Die Besuche aus `daten/History` direkt per SQL in einen DataFrame laden und je Tag zählen.

### Ü11 · Programm weitergeben (Kapitel 13, optional, 30 Min.)

**Basis**

1. PySide6 und PyInstaller installieren: `pip install -e ".[gui,weitergeben]"`. Die Oberfläche aus dem Quelltext starten (`python gui/werkstatt_gui.py`) und `--selbsttest` ausprobieren.
2. Die Oberfläche als Programmordner bauen: `pyinstaller --noconfirm --onedir --windowed --name werkstatt-gui -p src gui/werkstatt_gui.py`.
3. Das Ergebnis ohne aktive Umgebung aus einem anderen Ordner mit `--selbsttest` prüfen. Wie groß ist der Ordner, wie lange dauert der erste und der zweite Start?

**Vertiefung**

4. Zum Vergleich mit `--onefile` bauen und die Startzeiten vergleichen.
5. Den Linux-Build mit `bash gui/linux/bauen.sh` nachvollziehen (Docker nötig): Warum wird in `debian:12` gebaut, und was steht in der `.desktop`-Datei?
