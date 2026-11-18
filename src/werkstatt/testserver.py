"""Übungsserver: Forum „Stadtgespräch Musterstadt“ als Webseite und als JSON-API.

Starten:

    python -m werkstatt.testserver            # http://127.0.0.1:8000
    python -m werkstatt.testserver --port 8001

Der Server läuft nur auf dem eigenen Rechner und braucht nichts außer der
Standardbibliothek. So können wir Anfragen, Paginierung, Rate-Limits und Scraping
üben, ohne fremde Server zu belasten. → Handbuch 3.1 „Der Übungsserver“

Adressen
--------
Webseiten (Kapitel 5 und 6)
    /                         Startseite mit Links
    /robots.txt               Regeln für Crawler            → Handbuch 5.1
    /forum/                   Themenübersicht
    /forum/thema/<id>?seite=  Beiträge eines Themas, 10 je Seite
    /forum/mitglieder         Mitgliederliste als HTML-Tabelle
    /forum/mitglied/<name>    Profil (laut robots.txt gesperrt)
    /live/                    Beiträge werden per JavaScript nachgeladen → Handbuch 6

API (Kapitel 3 und 4) – Schlüssel im Header ``X-API-Key: schulung-2026``
    GET  /api/v1/echo                     zeigt Methode, Parameter und Header
    GET  /api/v1/themen
    GET  /api/v1/beitraege?seite=&pro_seite=&thema=   Paginierung nach Seiten
    GET  /api/v1/beitraege/<id>
    GET  /api/v2/beitraege?limit=&cursor=             Paginierung mit Cursor
    GET  /api/v1/stoerung                 die ersten beiden Aufrufe: 503
    GET  /api/v1/langsam?sekunden=3       antwortet absichtlich langsam
    POST /api/v1/meldungen                nimmt eine Meldung als JSON an
    GET  /api/live?seite=                 ohne Schlüssel, für die Seite /live/

Rate-Limit: höchstens ``LIMIT_PRO_SEKUNDE`` Anfragen je Sekunde und Schlüssel,
sonst Statuscode 429 mit Header ``Retry-After``. → Handbuch 4.5
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import threading
import time
from collections import deque
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

from werkstatt.daten import erzeuge_daten

API_SCHLUESSEL = "schulung-2026"
LIMIT_PRO_SEKUNDE = 5
BERLIN = ZoneInfo("Europe/Berlin")


class ForumServer(ThreadingHTTPServer):
    """HTTP-Server mit Daten und Zustand (Rate-Limit, Störungszähler)."""

    daemon_threads = True

    def __init__(self, adresse: tuple[str, int], limit_pro_sekunde: int = LIMIT_PRO_SEKUNDE):
        super().__init__(adresse, ForumHandler)
        self.themen, self.mitglieder, self.beitraege = erzeuge_daten()
        self.limit_pro_sekunde = limit_pro_sekunde
        self._anfragen: dict[str, deque[float]] = {}
        self._stoerung: dict[str, int] = {}
        self._sperre = threading.Lock()
        self.meldungen: list[dict] = []

    def zu_viele_anfragen(self, schluessel: str) -> bool:
        """Gleitendes Fenster: Zeitstempel der letzten Sekunde zählen."""
        jetzt = time.monotonic()
        with self._sperre:
            fenster = self._anfragen.setdefault(schluessel, deque())
            while fenster and jetzt - fenster[0] > 1.0:
                fenster.popleft()
            if len(fenster) >= self.limit_pro_sekunde:
                return True
            fenster.append(jetzt)
            return False

    def stoerung_zaehlen(self, schluessel: str) -> int:
        with self._sperre:
            self._stoerung[schluessel] = self._stoerung.get(schluessel, 0) + 1
            return self._stoerung[schluessel]


def _ortszeit(zeit_ms: int) -> datetime:
    return datetime.fromtimestamp(zeit_ms / 1000, tz=timezone.utc).astimezone(BERLIN)


def _seite_html(titel: str, inhalt: str, skript: str = "") -> bytes:
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>{html.escape(titel)} – Stadtgespräch Musterstadt</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; color: #222; }}
  header.kopf {{ border-bottom: 3px solid #1091C6; margin-bottom: 1rem; }}
  header.kopf a {{ color: #1091C6; text-decoration: none; font-weight: bold; }}
  article.beitrag {{ border: 1px solid #ccc; border-radius: 6px; padding: .6rem .9rem; margin: .7rem 0; }}
  article.beitrag header {{ font-size: .9rem; color: #555; }}
  .autor {{ font-weight: bold; color: #1091C6; }}
  table {{ border-collapse: collapse; }} th, td {{ border: 1px solid #ccc; padding: .3rem .6rem; text-align: left; }}
  nav.seiten a, button {{ margin-right: 1rem; }}
  .hinweis {{ color: #73A623; }}
</style>
</head>
<body>
<header class="kopf"><a href="/">Stadtgespräch Musterstadt</a> · <a href="/forum/">Forum</a> ·
<a href="/forum/mitglieder">Mitglieder</a> · <a href="/live/">Live</a></header>
<main>
<h1>{html.escape(titel)}</h1>
{inhalt}
</main>
<footer><p class="hinweis">Übungsseite – alle Inhalte sind frei erfunden.</p></footer>
{skript}
</body>
</html>""".encode("utf-8")


def _beitrag_html(b, autor_link: bool = True) -> str:
    zeit = _ortszeit(b.zeit_ms)
    autor = html.escape(b.autor)
    autor_html = (f'<a class="autor" href="/forum/mitglied/{autor}">{autor}</a>'
                  if autor_link else f'<span class="autor">{autor}</span>')
    return (
        f'<article class="beitrag" id="b{b.id}" data-id="{b.id}">\n'
        f'  <header>{autor_html} · '
        f'<time datetime="{zeit.isoformat()}">{zeit:%d.%m.%Y, %H:%M}</time></header>\n'
        f'  <p class="text">{html.escape(b.text)}</p>\n'
        f'  <footer><span class="antworten">{b.antworten} Antworten</span></footer>\n'
        f'</article>'
    )


LIVE_SKRIPT = """<script>
// Lädt Beiträge erst nach dem Seitenaufbau – requests sieht davon nichts. → Handbuch 6.1
let seite = 0, fertig = false, laeuft = false;
async function ladeMehr() {
  if (fertig || laeuft) return;
  laeuft = true;
  document.querySelector('#status').textContent = 'Lädt …';
  await new Promise(r => setTimeout(r, 600));          // künstliche Verzögerung
  const antwort = await fetch('/api/live?seite=' + (seite + 1));
  const daten = await antwort.json();
  seite = daten.seite;
  for (const b of daten.daten) {
    const a = document.createElement('article');
    a.className = 'beitrag'; a.dataset.id = b.id; a.id = 'b' + b.id;
    const zeit = new Date(b.zeit_ms).toLocaleString('de-DE', {timeZone: 'Europe/Berlin'});
    a.innerHTML = '<header><span class="autor"></span> · <time></time></header><p class="text"></p>';
    a.querySelector('.autor').textContent = b.autor;
    a.querySelector('time').textContent = zeit;
    a.querySelector('time').setAttribute('datetime', new Date(b.zeit_ms).toISOString());
    a.querySelector('.text').textContent = b.text;
    document.querySelector('#beitraege').appendChild(a);
  }
  fertig = seite >= daten.seiten;
  document.querySelector('#status').textContent =
    fertig ? 'Alle Beiträge geladen.' : 'Seite ' + seite + ' von ' + daten.seiten;
  document.querySelector('#mehr').hidden = fertig;
  laeuft = false;
}
document.querySelector('#mehr').addEventListener('click', ladeMehr);
// Endlos-Scrollen: Erreicht der Platzhalter am Ende den sichtbaren Bereich, wird nachgeladen.
new IntersectionObserver(e => { if (e[0].isIntersecting) ladeMehr(); })
  .observe(document.querySelector('#ende'));
</script>"""


class ForumHandler(BaseHTTPRequestHandler):
    server: ForumServer
    server_version = "MusterstadtForum/1.0"

    # Kein Protokoll jeder Anfrage auf der Konsole – stört bei Übungen und Tests.
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    # ---------- Hilfsfunktionen ----------
    def _sende(self, status: int, inhalt: bytes, typ: str, kopf: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(inhalt)))
        for name, wert in (kopf or {}).items():
            self.send_header(name, wert)
        self.end_headers()
        self.wfile.write(inhalt)

    def _json(self, status: int, daten, kopf: dict[str, str] | None = None) -> None:
        inhalt = json.dumps(daten, ensure_ascii=False, indent=2).encode("utf-8")
        self._sende(status, inhalt, "application/json; charset=utf-8", kopf)

    def _html(self, status: int, inhalt: bytes) -> None:
        self._sende(status, inhalt, "text/html; charset=utf-8")

    def _fehler(self, status: HTTPStatus, text: str, kopf: dict[str, str] | None = None) -> None:
        self._json(status, {"fehler": text, "status": int(status)}, kopf)

    def _api_zugang(self) -> bool:
        """Prüft Schlüssel und Rate-Limit. False = Antwort ist schon gesendet."""
        schluessel = self.headers.get("X-API-Key")
        if schluessel != API_SCHLUESSEL:
            self._fehler(HTTPStatus.UNAUTHORIZED, "API-Schlüssel fehlt oder ist falsch")
            return False
        if self.server.zu_viele_anfragen(schluessel):
            self._fehler(HTTPStatus.TOO_MANY_REQUESTS, "Zu viele Anfragen – bitte warten",
                         {"Retry-After": "1"})
            return False
        return True

    @staticmethod
    def _zahl(params: dict, name: str, standard: int, minimum: int = 1, maximum: int = 100) -> int:
        try:
            wert = int(params.get(name, [standard])[0])
        except ValueError:
            wert = standard
        return max(minimum, min(maximum, wert))

    # ---------- GET ----------
    def do_GET(self) -> None:  # noqa: N802 – Name vorgegeben
        teile = urlparse(self.path)
        pfad, params = teile.path, parse_qs(teile.query)
        s = self.server

        if pfad == "/":
            self._html(200, _seite_html("Willkommen", (
                "<p>Übungsforum für die Schulung „Python Aufbau“.</p><ul>"
                '<li><a href="/forum/">Forum</a></li>'
                '<li><a href="/forum/mitglieder">Mitglieder</a></li>'
                '<li><a href="/live/">Live-Ansicht (JavaScript)</a></li>'
                '<li><a href="/api/v1/echo">API: Echo</a></li></ul>')))
        elif pfad == "/robots.txt":
            self._sende(200, (b"User-agent: *\nDisallow: /forum/mitglied/\nDisallow: /api/\n"
                              b"Crawl-delay: 1\n"), "text/plain; charset=utf-8")
        elif pfad == "/forum/":
            zeilen = []
            for t in s.themen:
                anzahl = sum(1 for b in s.beitraege if b.thema_id == t.id)
                zeilen.append(f'<li><a href="/forum/thema/{t.id}">{html.escape(t.titel)}</a> '
                              f'<span class="anzahl">{anzahl} Beiträge</span></li>')
            self._html(200, _seite_html("Forum", '<ul class="themen">' + "".join(zeilen) + "</ul>"))
        elif pfad.startswith("/forum/thema/"):
            self._thema_seite(pfad, params)
        elif pfad == "/forum/mitglieder":
            zeilen = "".join(
                f"<tr><td>{html.escape(m.name)}</td><td>{m.seit}</td>"
                f"<td>{m.beitraege}</td><td>{html.escape(m.ort)}</td></tr>"
                for m in s.mitglieder)
            tabelle = ('<table id="mitglieder"><thead><tr><th>Name</th><th>Mitglied seit</th>'
                       f"<th>Beiträge</th><th>Ort</th></tr></thead><tbody>{zeilen}</tbody></table>")
            self._html(200, _seite_html("Mitglieder", tabelle))
        elif pfad.startswith("/forum/mitglied/"):
            name = pfad.rsplit("/", 1)[-1]
            treffer = [m for m in s.mitglieder if m.name == name]
            if not treffer:
                self._html(404, _seite_html("Nicht gefunden", "<p>Dieses Mitglied gibt es nicht.</p>"))
                return
            m = treffer[0]
            self._html(200, _seite_html(m.name, f"<p>Mitglied seit {m.seit}, {m.beitraege} Beiträge.</p>"))
        elif pfad == "/live/":
            inhalt = ('<p id="status">Seite wird aufgebaut …</p><div id="beitraege"></div>'
                      '<button id="mehr" type="button">Mehr laden</button><div id="ende"></div>')
            self._html(200, _seite_html("Live", inhalt, LIVE_SKRIPT))
        elif pfad == "/api/live":
            self._seitenweise(params, pro_seite_standard=10)
        elif pfad.startswith("/api/"):
            self._api_get(pfad, params)
        else:
            self._html(404, _seite_html("Nicht gefunden", "<p>Diese Seite gibt es nicht.</p>"))

    def _thema_seite(self, pfad: str, params: dict) -> None:
        s = self.server
        try:
            thema_id = int(pfad.rsplit("/", 1)[-1])
            thema = next(t for t in s.themen if t.id == thema_id)
        except (ValueError, StopIteration):
            self._html(404, _seite_html("Nicht gefunden", "<p>Dieses Thema gibt es nicht.</p>"))
            return
        alle = [b for b in s.beitraege if b.thema_id == thema_id]
        pro_seite = 10
        seiten = max(1, -(-len(alle) // pro_seite))
        seite = self._zahl(params, "seite", 1, 1, seiten)
        ausschnitt = alle[(seite - 1) * pro_seite: seite * pro_seite]
        navigation = ['<nav class="seiten">']
        if seite > 1:
            navigation.append(f'<a rel="prev" href="?seite={seite - 1}">Zurück</a>')
        navigation.append(f'<span class="position">Seite {seite} von {seiten}</span>')
        if seite < seiten:
            navigation.append(f'<a rel="next" href="?seite={seite + 1}">Weiter</a>')
        navigation.append("</nav>")
        inhalt = "\n".join(_beitrag_html(b) for b in ausschnitt) + "\n" + " ".join(navigation)
        self._html(200, _seite_html(thema.titel, inhalt))

    def _seitenweise(self, params: dict, pro_seite_standard: int = 20, thema: int | None = None) -> None:
        daten = self.server.beitraege
        if thema is not None:
            daten = [b for b in daten if b.thema_id == thema]
        pro_seite = self._zahl(params, "pro_seite", pro_seite_standard, 1, 50)
        seiten = max(1, -(-len(daten) // pro_seite))
        seite = self._zahl(params, "seite", 1, 1, 10_000)
        ausschnitt = daten[(seite - 1) * pro_seite: seite * pro_seite]
        self._json(200, {
            "seite": seite, "pro_seite": pro_seite, "seiten": seiten, "gesamt": len(daten),
            "daten": [b.als_dict() for b in ausschnitt],
        })

    def _api_get(self, pfad: str, params: dict) -> None:
        if not self._api_zugang():
            return
        s = self.server
        if pfad == "/api/v1/echo":
            self._json(200, {
                "methode": "GET", "pfad": pfad,
                "parameter": {k: v if len(v) > 1 else v[0] for k, v in params.items()},
                "header": dict(self.headers.items()),
            })
        elif pfad == "/api/v1/themen":
            self._json(200, [{"id": t.id, "titel": t.titel} for t in s.themen])
        elif pfad == "/api/v1/beitraege":
            thema = params.get("thema", [None])[0]
            self._seitenweise(params, thema=int(thema) if thema and thema.isdigit() else None)
        elif pfad.startswith("/api/v1/beitraege/"):
            try:
                nummer = int(pfad.rsplit("/", 1)[-1])
                self._json(200, next(b for b in s.beitraege if b.id == nummer).als_dict())
            except (ValueError, StopIteration):
                self._fehler(HTTPStatus.NOT_FOUND, "Beitrag nicht gefunden")
        elif pfad == "/api/v2/beitraege":
            self._cursor_seite(params)
        elif pfad == "/api/v1/stoerung":
            if s.stoerung_zaehlen(self.headers["X-API-Key"]) <= 2:
                self._fehler(HTTPStatus.SERVICE_UNAVAILABLE, "Dienst vorübergehend nicht erreichbar")
            else:
                self._json(200, {"status": "ok"})
        elif pfad == "/api/v1/langsam":
            sekunden = self._zahl(params, "sekunden", 3, 0, 10)
            time.sleep(sekunden)
            self._json(200, {"gewartet": sekunden})
        else:
            self._fehler(HTTPStatus.NOT_FOUND, "Unbekannte Adresse")

    def _cursor_seite(self, params: dict) -> None:
        """Cursor = verschlüsselte Position (hier: Base64 der letzten ID). → Handbuch 4.4"""
        limit = self._zahl(params, "limit", 25, 1, 50)
        cursor = params.get("cursor", [""])[0]
        nach_id = 0
        if cursor:
            try:
                nach_id = int(base64.urlsafe_b64decode(cursor.encode()).decode())
            except (ValueError, UnicodeDecodeError):
                self._fehler(HTTPStatus.BAD_REQUEST, "Ungültiger Cursor")
                return
        rest = [b for b in self.server.beitraege if b.id > nach_id]
        ausschnitt = rest[:limit]
        naechster = None
        if len(rest) > limit:
            naechster = base64.urlsafe_b64encode(str(ausschnitt[-1].id).encode()).decode()
        self._json(200, {"daten": [b.als_dict() for b in ausschnitt], "naechster_cursor": naechster})

    # ---------- POST ----------
    def do_POST(self) -> None:  # noqa: N802
        pfad = urlparse(self.path).path
        if pfad != "/api/v1/meldungen":
            self._fehler(HTTPStatus.NOT_FOUND, "Unbekannte Adresse")
            return
        if not self._api_zugang():
            return
        laenge = int(self.headers.get("Content-Length", 0))
        try:
            daten = json.loads(self.rfile.read(laenge) or b"{}")
        except json.JSONDecodeError:
            self._fehler(HTTPStatus.BAD_REQUEST, "Kein gültiges JSON")
            return
        if not isinstance(daten, dict) or "beitrag_id" not in daten or "grund" not in daten:
            self._fehler(HTTPStatus.BAD_REQUEST, "Felder beitrag_id und grund sind Pflicht")
            return
        meldung = {"id": len(self.server.meldungen) + 1, **daten, "status": "eingegangen"}
        self.server.meldungen.append(meldung)
        self._json(HTTPStatus.CREATED, meldung, {"Location": f"/api/v1/meldungen/{meldung['id']}"})


def starte_im_hintergrund(port: int = 0, limit_pro_sekunde: int = LIMIT_PRO_SEKUNDE) -> tuple[ForumServer, str]:
    """Startet den Server in einem eigenen Thread (für Tests und Skripte).

    Port 0 = das Betriebssystem wählt einen freien Port. Rückgabe: Server und Basis-URL.
    """
    server = ForumServer(("127.0.0.1", port), limit_pro_sekunde)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Übungsserver „Stadtgespräch Musterstadt“")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--limit", type=int, default=LIMIT_PRO_SEKUNDE,
                        help="Anfragen je Sekunde und API-Schlüssel (Standard: %(default)s)")
    args = parser.parse_args()
    server = ForumServer(("127.0.0.1", args.port), args.limit)
    print(f"Übungsserver läuft auf http://127.0.0.1:{args.port}  (Beenden mit Strg+C)")
    print(f"API-Schlüssel: {API_SCHLUESSEL}  ·  Rate-Limit: {args.limit} Anfragen/Sekunde")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer beendet.")


if __name__ == "__main__":
    main()
