# Linux-Build der Oberfläche mit PyInstaller (onedir). Aufruf über bauen.sh.
# STATUS: UNGETESTET (beim Erstellen lief kein Docker-Daemon).
#
# Warum ein Container mit debian:12?
#  - PyInstaller baut nur für das System, auf dem es läuft (kein Cross-Build).
#  - Das Programm braucht zur Laufzeit mindestens die glibc des Build-Systems.
#    Deshalb auf der ältesten Zielversion bauen: auf Debian 12 gebaut läuft es
#    auch auf 13, umgekehrt nicht.
#  - amd64 ausdrücklich, weil die Arbeitsplatzrechner x86_64 sind. Auf Apple
#    Silicon wird emuliert.
FROM --platform=linux/amd64 debian:12

ENV DEBIAN_FRONTEND=noninteractive PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# python3 ist auf Debian 12 die Version 3.11 (werkstatt verlangt >= 3.11).
# binutils: PyInstaller braucht objdump zum Untersuchen der Bibliotheken.
# Die libxcb-, xkbcommon- und wayland-Pakete müssen schon beim BAUEN da sein:
# PyInstaller sucht die Abhängigkeiten der Qt-Plattform-Plugins (xcb, wayland)
# per ldd und packt sie ein. Was hier fehlt, fehlt später im Paket.
# libGL/libEGL packt PyInstaller absichtlich nicht ein, sie gehören zum
# Grafiktreiber des Zielsystems; hier stehen sie nur für den Selbsttest.
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-venv binutils ca-certificates tzdata \
        libgl1 libegl1 libfontconfig1 libfreetype6 libdbus-1-3 libglib2.0-0 \
        libxkbcommon0 libxkbcommon-x11-0 libx11-xcb1 libxcb-cursor0 libxcb-icccm4 \
        libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
        libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libxcb-xfixes0 libxcb-sync1 \
        libxcb-shm0 libxcb-util1 libwayland-client0 libwayland-cursor0 \
        libwayland-egl1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /bau
COPY gui/requirements-gui.txt .
RUN python3 -m venv /opt/venv \
 && /opt/venv/bin/pip install -r requirements-gui.txt "pyinstaller>=6.11"

# werkstatt nur als Quelltext (--paths), nicht per pip installieren: Das
# pyproject des Kursprojekts zöge sonst Playwright, pandas und SQLAlchemy mit.
COPY projekt/src ./projekt/src
COPY gui/*.py ./gui/

# --onedir: Ordner statt Einzeldatei (schneller Start, kein Entpacken nach /tmp,
# Qt-Bibliotheken bleiben austauschbar). --windowed wirkt nur unter Windows und
# macOS; unter Linux regelt das die .desktop-Datei mit Terminal=false.
RUN /opt/venv/bin/pyinstaller --noconfirm --onedir --name werkstatt-gui \
        --log-level WARN --paths projekt/src \
        --exclude-module tkinter --exclude-module pytest \
        --distpath /bau/dist --workpath /bau/work --specpath /bau \
        gui/werkstatt_gui.py \
 && cd /tmp && QT_QPA_PLATFORM=offscreen /bau/dist/werkstatt-gui/werkstatt-gui --selbsttest
