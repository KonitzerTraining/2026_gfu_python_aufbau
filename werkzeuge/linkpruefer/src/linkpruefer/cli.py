"""Kommandozeile des linkpruefer.

Übung (→ Handbuch 2.5): Das Werkzeug wartet fest 5 Sekunden auf jede Antwort und
schickt die Standardkennung von requests. Passen Sie es an: eine Option ``--timeout``
und eine eigene Kennung (User-Agent). Die Stellen sind unten mit ANPASSEN markiert.
"""

from __future__ import annotations

import argparse
import sys

import requests

TIMEOUT = 5          # ANPASSEN: als Option --timeout anbieten


def pruefe(url: str, timeout: float = TIMEOUT) -> tuple[str, str]:
    """Liefert (url, Ergebnis) – Statuscode oder Fehlerart."""
    try:
        # ANPASSEN: eigene Kennung mitschicken, z. B. headers={"User-Agent": "..."}
        antwort = requests.get(url, timeout=timeout, allow_redirects=True)
        return url, str(antwort.status_code)
    except requests.Timeout:
        return url, "Zeitüberschreitung"
    except requests.RequestException as fehler:
        return url, type(fehler).__name__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="linkpruefer", description=__doc__.splitlines()[0])
    parser.add_argument("urls", nargs="*", help="zu prüfende Adressen")
    parser.add_argument("--datei", help="Textdatei mit einer URL je Zeile")
    args = parser.parse_args(argv)

    urls = list(args.urls)
    if args.datei:
        with open(args.datei, encoding="utf-8") as datei:
            urls += [z.strip() for z in datei if z.strip() and not z.startswith("#")]
    if not urls:
        parser.error("keine URLs angegeben")

    fehler = 0
    for url, ergebnis in map(pruefe, urls):
        ok = ergebnis.isdigit() and int(ergebnis) < 400
        fehler += not ok
        print(f"{'OK ' if ok else 'XX '} {ergebnis:>18}  {url}")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
