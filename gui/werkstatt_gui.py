#!/usr/bin/env python3
"""OSINT-Werkstatt: grafische Oberfläche mit PySide6. → Handbuch 12 und 13

    python gui/werkstatt_gui.py               Fenster öffnen
    python gui/werkstatt_gui.py --selbsttest  ohne Bildschirm prüfen: Logik und
                                              Qt-Fenster offscreen (0 = bestanden)

Diese Datei ist zugleich der Einstiegspunkt für PyInstaller. Die Importe stehen in
den Zweigen: Der Selbsttest der Logik soll auch dann laufen und eine klare Meldung
liefern, wenn Qt fehlt oder nicht startet.
"""

import argparse
import logging
import os
import sys
import tempfile


def main() -> int:
    parser = argparse.ArgumentParser(description="OSINT-Werkstatt")
    parser.add_argument("--selbsttest", action="store_true",
                        help="ohne Fenster prüfen, ob Logik und Qt-Plugins laufen")
    # parse_known_args: unbekannte Schalter (z. B. -platform xcb) gehen an Qt
    args, rest = parser.parse_known_args()
    if args.selbsttest:
        import kern
        ergebnis = kern.selbsttest()
        # Eigener Wegwerf-Ordner für den Qt-Teil: Das Fenster richtet ein
        # Protokoll ein, und das gehört nicht in die echte Ablage.
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["WERKSTATT_ABLAGE"] = tmp
            import oberflaeche
            ergebnis |= oberflaeche.qt_selbsttest()
            logging.shutdown()
        return ergebnis
    import oberflaeche
    return oberflaeche.main([sys.argv[0], *rest])


if __name__ == "__main__":
    sys.exit(main())
