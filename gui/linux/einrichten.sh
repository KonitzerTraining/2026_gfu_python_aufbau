#!/bin/sh
# Einrichten ohne root: Programmordner nach ~/.local/opt kopieren, Startmenü-Eintrag
# anlegen. Aufruf im entpackten Ordner:  ./einrichten.sh
# Eine Einrichtung ist nicht nötig, ./werkstatt-gui startet auch direkt.
set -eu
QUELLE=$(cd "$(dirname "$0")" && pwd)
ZIEL="$HOME/.local/opt/osint-werkstatt"
mkdir -p "$ZIEL" "$HOME/.local/share/applications"
cp -a "$QUELLE/." "$ZIEL/"
# Der Dateiname passt zum Namen, den das Programm unter Wayland meldet
sed "s|@PFAD@|$ZIEL|" "$QUELLE/osint-werkstatt.desktop" \
    > "$HOME/.local/share/applications/osint-werkstatt.desktop"
echo "Eingerichtet: $ZIEL  (Startmenü: OSINT-Werkstatt)"
