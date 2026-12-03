# Änderungen

Das Projekt trägt dieselbe Versionsnummer wie das Handbuch „Python Aufbau“. Jede Version ist im Git-Repository als Tag hinterlegt (`v1.0`, `v1.1` …).

```bash
git checkout v1.0      # genau diesen Stand auschecken
git diff v1.0 v1.1     # Änderungen zwischen zwei Ständen
```

## v1.3 – 03.12.2026

Handbuch Version 1.3 (`Python_Aufbau_Handbuch_v1.3.pdf`).

- Neu: grafische Oberfläche mit PySide6 im Ordner `gui/` (Merkmale aus Text, Zeitstempel umrechnen, Browserverlauf), Extra `gui` in `pyproject.toml`, Tests in `tests/test_gui.py`. Handbuch Kapitel 12 „Eine Oberfläche mit PySide6“ ersetzt die Abschlussübung Auswertungskette.
- Kapitel 13 verpackt jetzt die Oberfläche mit PyInstaller (onedir, Linux-Build in Debian 12, tar.gz, .deb, AppImage).
- Übungen: Die Übung Auswertungskette entfällt, „Programm weitergeben“ ist jetzt Ü11 (bisher Ü12). Das Modul `werkstatt.kette` bleibt im Projekt.
- Im Handbuch beginnt jedes Thema mit einem einfachen, fallunabhängigen Einführungsbeispiel.
- 82 Tests (6 davon nur mit PySide6).
- Zusätzliche Vorführungen ohne Server, nur Standardbibliothek: `beispiele/demo_hashen.py` (Dateien hashen, SHA256SUMS schreiben und prüfen) und `beispiele/demo_urls.py` (URLs zerlegen, Tracking-Parameter entfernen, vereinheitlichen).

## v1.2 – 02.12.2026

Handbuch Version 1.2, jetzt als PDF im Projekt (`Python_Aufbau_Handbuch_v1.2.pdf`). Der Code ist gegenüber v1.0 unverändert.

- Jedes Listing nennt in der ersten Zeile seine Datei im Kursprojekt (oder dass es ein freies Beispiel ist), der Text davor sagt, warum es an dieser Stelle steht.
- Paginierung mit Cursor ausführlicher erklärt: was der Server schickt, der Ablauf in Runden, die Methode `alle_mit_cursor`.
- Aufrufe aller Skripte mit Varianten, etwa Protokoll in eine Datei (`2> abruf.log`, `> lauf.log 2>&1`, `| tee`), Optionen von Übungsserver, pytest, `linkpruefer` und `kette`; Übersicht im Anhang „Skripte und Aufrufe“.
- Seit Handbuch 1.1: `pip freeze`, Projekt mit uv, Arbeiten ohne Internet, Hinweise zu PowerShell und VS Code, Auffrischung zu Klassen; neu in 1.2 ein kurzer Abschnitt „Hintergrundwissen“.

## v1.0 – 18.11.2026

Handbuch Version 1.0 (erste Fassung).

- Übungsserver „Stadtgespräch Musterstadt“ (nur Standardbibliothek): Forum als HTML, Live-Seite mit JavaScript, JSON-API mit API-Schlüssel, Paginierung nach Seiten und mit Cursor, Rate-Limit (429 mit `Retry-After`), Störungs- und Langsam-Endpunkt, POST.
- Module je Kapitel: `abruf`, `scraping`, `browser`, `muster`, `zeit`, `verlauf`, `sammlung`, `auswertung`, `kette`.
- Fiktive Daten: 120 Forumsbeiträge, Chrome-ähnlicher Browserverlauf, Messenger-Datenbank mit Apple-Zeit, Hinweise als CSV (Windows-1252), Bankauskunft als Excel.
- Beispielskripte `beispiele/k03_…` bis `k11_…`, Übungen Ü1–Ü12, Übungswerkzeug `linkpruefer`.
- 73 Tests mit pytest (davon 3 mit Playwright/Chromium).
