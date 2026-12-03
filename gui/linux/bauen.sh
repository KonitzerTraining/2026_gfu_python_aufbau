#!/usr/bin/env bash
# Baut die Oberfläche für Debian 12 und neuer (x86_64) in einem debian:12-Container.
# STATUS: UNGETESTET (beim Erstellen lief kein Docker-Daemon).
#
#   bash gui/linux/bauen.sh            (im Kursprojekt, Docker muss laufen)
#
# Ergebnis außerhalb des Projekts, in $AUSGABE (Standard ~/werkstatt-gui-ausgabe):
#   werkstatt-gui/                          Programmordner (onedir)
#   werkstatt-gui-linux-x86_64.tar.gz       zum Weitergeben, dazu .sha256
# Auf Apple Silicon wird amd64 emuliert, das dauert einige Minuten.
set -euo pipefail
HIER=$(cd "$(dirname "$0")" && pwd)                 # gui/linux
GUI=$(dirname "$HIER")                              # gui
PROJEKT=$(dirname "$GUI")                           # Kursprojekt
AUSGABE=${AUSGABE:-$HOME/werkstatt-gui-ausgabe}
KONTEXT=$(mktemp -d)
trap 'rm -rf "$KONTEXT"' EXIT

# Schlanker Build-Kontext: nur Oberfläche und werkstatt-Quelltext, kein .venv
mkdir -p "$KONTEXT/gui" "$KONTEXT/projekt"
cp "$GUI"/*.py "$GUI/requirements-gui.txt" "$KONTEXT/gui/"
cp -R "$PROJEKT/src" "$KONTEXT/projekt/"
find "$KONTEXT" -name __pycache__ -prune -exec rm -rf {} +
find "$KONTEXT" -name "*.egg-info" -prune -exec rm -rf {} +

docker build --platform linux/amd64 -f "$HIER/Dockerfile" -t werkstatt-gui-bau "$KONTEXT"

# Ergebnis aus dem Image kopieren (Container nur anlegen, nicht starten)
id=$(docker create --platform linux/amd64 werkstatt-gui-bau)
rm -rf "$AUSGABE/werkstatt-gui" && mkdir -p "$AUSGABE"
docker cp "$id:/bau/dist/werkstatt-gui" "$AUSGABE/"
docker rm "$id" >/dev/null

cp "$HIER/osint-werkstatt.desktop" "$HIER/einrichten.sh" "$AUSGABE/werkstatt-gui/"
chmod +x "$AUSGABE/werkstatt-gui/einrichten.sh" "$AUSGABE/werkstatt-gui/werkstatt-gui"
cd "$AUSGABE"
# tar.gz statt zip: tar erhält die Ausführungsrechte
tar czf werkstatt-gui-linux-x86_64.tar.gz werkstatt-gui
shasum -a 256 werkstatt-gui-linux-x86_64.tar.gz | tee werkstatt-gui-linux-x86_64.tar.gz.sha256
du -sh werkstatt-gui werkstatt-gui-linux-x86_64.tar.gz
