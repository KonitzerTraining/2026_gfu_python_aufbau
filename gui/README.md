# OSINT-Werkstatt · Oberfläche mit PySide6

Grafische Oberfläche über dem Paket `werkstatt`, gedacht für Sachbearbeiter ohne Python-Kenntnisse. Sie enthält keine eigene Fachlogik, sondern ruft die Funktionen aus `src/werkstatt` auf. Dazu kommt, was eine Oberfläche zusätzlich braucht: eine Ablage je Vorgang, Prüfsummen, ein Protokoll und Fehlerdialoge. Erklärt wird sie im Handbuch in Kapitel 12, das Weitergeben als Programmordner in Kapitel 13 (Übung Ü11).

## Drei Reiter

| Reiter | Was man tut | Was dahinter aus `werkstatt` läuft |
|---|---|---|
| Merkmale aus Text | Text einfügen oder Datei laden, „Merkmale suchen“, „Ergebnis sichern“ | `muster.merkmale_finden`, CSV über `verlauf.als_csv` |
| Zeitstempel umrechnen | Format wählen, je Zeile ein Wert, „Umrechnen“, „Ergebnis sichern“ | `zeit.aus_unix`, `aus_webkit`, `aus_mac`, `automatisch`, `formatiert` |
| Browserverlauf | Chromium-Datei `History` wählen (oder fiktive Beispieldatei), URL-Filter, „Auswerten“ | `verlauf.als_kopie_oeffnen`, `anzahl_zeilen`, `besuche`, `als_csv` |

Die Oberfläche braucht nur `muster`, `zeit` und `verlauf`. Diese drei Module kommen mit der Standardbibliothek aus. Im gebauten Programm stecken deshalb weder pandas noch SQLAlchemy noch Playwright.

## Dateien

| Datei | Inhalt |
|---|---|
| `werkstatt_gui.py` | Einstieg; `--selbsttest` prüft ohne Bildschirm. Zugleich Einstiegspunkt für PyInstaller |
| `oberflaeche.py` | PySide6: Hauptfenster, Reiter, Arbeiter-Thread, Logging-Handler, Tabellenmodell |
| `kern.py` | ohne Qt: Ablage, SHA-256, Protokoll, Aufrufe in `werkstatt`, Selbsttest der Logik |
| `requirements-gui.txt` | Abhängigkeiten für den Linux-Build im Container |
| `linux/Dockerfile`, `linux/bauen.sh` | Build für Debian 12 und neuer in einem `debian:12`-Container |
| `linux/einrichten.sh`, `linux/osint-werkstatt.desktop` | Einrichten ohne root, Eintrag im Startmenü |

Der Test liegt bei den anderen Tests: `tests/test_gui.py`.

## Starten

Im Kursprojekt mit aktiver Umgebung. PySide6 kommt über den Zusatz `gui` dazu:

```bash
pip install -e ".[gui]"               # mit uv: uv pip install -e ".[gui]"
python gui/werkstatt_gui.py           # Fenster öffnen
python gui/werkstatt_gui.py --selbsttest
pytest -q tests/test_gui.py           # ohne PySide6 werden die Fenstertests übersprungen
```

Unter Linux braucht PySide6 einige Bibliotheken des Systems. Fehlt eine, meldet Qt „Could not load the Qt platform plugin xcb“. Auf Debian und Ubuntu hilft:

```bash
sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1 \
    libxcb-render-util0 libxcb-xinerama0 libegl1
```

## Ablage und Protokoll

- Jeder Vorgang bekommt einen Ordner `~/OSINT-Werkstatt/<UTC-Zeitpunkt>_<art>/`, etwa `20261203T091530Z_verlauf`. Die Umgebungsvariable `WERKSTATT_ABLAGE` ändert den Ort.
- In jedem Vorgangsordner liegt `SHA256SUMS` im Format von `sha256sum`. Jede Summe steht zusätzlich im Protokoll.
- Den Browserverlauf öffnet die Oberfläche nur als Kopie und schreibgeschützt. Die Quelle wird vor und nach der Auswertung gehasht.
- Das Protokoll liegt in `~/OSINT-Werkstatt/protokoll/JJJJ-MM-TT.log`, mit UTC-Zeiten. Am Anfang jedes Laufs stehen Versionen, System, Benutzer und Rechner, in der gebauten Fassung auch der SHA-256 der Programmdatei.

Einen Vorgangsordner prüft man ohne das Programm:

```bash
cd ~/OSINT-Werkstatt/20261203T091530Z_verlauf
sha256sum -c SHA256SUMS               # macOS: shasum -a 256 -c SHA256SUMS
```

## Weitergeben

PyInstaller als Programmordner (onedir), unter macOS und Windows mit `--windowed`:

```bash
pip install -e ".[gui,weitergeben]"
pyinstaller --noconfirm --onedir --windowed --name werkstatt-gui -p src gui/werkstatt_gui.py
dist/werkstatt-gui/werkstatt-gui --selbsttest
```

Für Linux baut `bash gui/linux/bauen.sh` in einem `debian:12`-Container (Docker muss laufen). Das Ergebnis landet außerhalb des Projekts in `~/werkstatt-gui-ausgabe`, als Programmordner und als `werkstatt-gui-linux-x86_64.tar.gz` mit `.sha256`. Beim Sachbearbeiter:

```bash
tar xzf werkstatt-gui-linux-x86_64.tar.gz
./werkstatt-gui/werkstatt-gui           # direkt starten
./werkstatt-gui/einrichten.sh           # optional: nach ~/.local/opt und ins Startmenü
```

Begründungen, Versionsgrenzen (glibc), `.deb` und AppImage stehen im Handbuch in Kapitel 13.

## Stand der Prüfung

Geprüft auf macOS (arm64) mit Python 3.14, PySide6-Essentials 6.12.1 und PyInstaller 6.22: `tests/test_gui.py`, `--selbsttest` aus dem Quelltext und mit dem gebauten Programmordner. Nicht geprüft sind der Linux-Build in `linux/` (ohne laufenden Docker-Daemon), Windows und das sichtbare Fenster am echten Bildschirm mit Dateidialogen und „Ablage öffnen“.
