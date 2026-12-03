"""Vorführung: URLs zerlegen und vereinheitlichen mit urllib.parse (nur Standardbibliothek).

Läuft überall, auch ohne Kursprojekt und ohne Netz:  python beispiele/demo_urls.py
Alle Adressen sind erfunden (example.org, example.com, example.net).
"""
from collections import Counter
from urllib.parse import parse_qsl, unquote, urlencode, urljoin, urlsplit, urlunsplit

# --- Teil 1: Eine URL in ihre Teile zerlegen ----------------------------------
print("== Teil 1: Bestandteile einer URL")
url = "https://Shop.Example.org:443/angebote/e-bike?id=4711&utm_source=fb&fbclid=AbC123#bewertungen"
teile = urlsplit(url)
print(f"  scheme   = {teile.scheme}")      # Protokoll
print(f"  netloc   = {teile.netloc}")      # Host samt Port
print(f"  hostname = {teile.hostname}")    # nur der Host, schon klein geschrieben
print(f"  port     = {teile.port}")
print(f"  path     = {teile.path}")
print(f"  query    = {teile.query}")       # alles nach dem ?
print(f"  fragment = {teile.fragment}")    # alles nach dem # – wird nie an den Server geschickt

# --- Teil 2: Parameter lesen ----------------------------------------------------
print("\n== Teil 2: Query-Parameter als Liste von Paaren")
print(" ", parse_qsl(teile.query))
# parse_qsl statt dict: Parameter dürfen mehrfach vorkommen (?tag=a&tag=b), die Reihenfolge bleibt.

# --- Teil 3: Prozent-Kodierung ---------------------------------------------------
print("\n== Teil 3: Kodierte Zeichen lesbar machen")
kodiert = "https://example.net/suche?q=Fahrr%C3%A4der%20g%C3%BCnstig"
print(f"  {kodiert}\n  → {unquote(kodiert)}")

# --- Teil 4: Relative Links vollständig machen ----------------------------------
print("\n== Teil 4: Relative Links auflösen")
basis = "https://forum.example.com/thema/12/seite/2"
for link in ["../3", "/mitglieder", "?sort=neu", "https://example.org/extern"]:
    print(f"  {link:28} → {urljoin(basis, link)}")


# --- Teil 5: Vereinheitlichen – Tracking entfernen, Schreibweise angleichen ------
TRACKING = {"fbclid", "gclid", "igshid", "mc_eid", "ref"}


def vereinheitlichen(url: str) -> str:
    """Bringt verschiedene Schreibweisen desselben Ziels auf eine Form.

    Host klein, Standard-Port und 'www.' weg, Tracking-Parameter (utm_* und TRACKING) weg,
    übrige Parameter sortiert, Fragment weg, abschließender Schrägstrich weg.
    """
    t = urlsplit(url.strip())
    host = (t.hostname or "").removeprefix("www.")
    if t.port and t.port not in (80, 443):          # nur ungewöhnliche Ports behalten
        host = f"{host}:{t.port}"
    parameter = sorted((k, v) for k, v in parse_qsl(t.query, keep_blank_values=True)
                       if not k.startswith("utm_") and k not in TRACKING)
    pfad = t.path.rstrip("/") or "/"
    return urlunsplit((t.scheme.lower(), host, pfad, urlencode(parameter), ""))


print("\n== Teil 5: Fünf Links aus verschiedenen Quellen – wie viele Ziele sind es?")
gesammelt = [
    "https://www.e-bike-outlet.example.org/angebot?id=4711&utm_source=facebook",
    "https://E-Bike-Outlet.example.org:443/angebot/?fbclid=IwAR0xyz&id=4711",
    "http://e-bike-outlet.example.org/angebot?id=4711#kontakt",
    "https://e-bike-outlet.example.org/angebot?id=4712&utm_medium=whatsapp",
    "https://e-bike-outlet.example.org/impressum?ref=footer",
]
for roh in gesammelt:
    print(f"  {vereinheitlichen(roh)}")

# --- Teil 6: Auswerten – Domains und Ziele zählen ------------------------------
print("\n== Teil 6: Auswertung")
ziele = Counter(vereinheitlichen(u) for u in gesammelt)
domains = Counter(urlsplit(u).hostname.removeprefix("www.") for u in gesammelt)
print(f"  {len(gesammelt)} Links, {len(ziele)} verschiedene Ziele, {len(domains)} Domain(s)")
for ziel, anzahl in ziele.most_common():
    print(f"  {anzahl}×  {ziel}")
print("\nHinweis: http und https bleiben bewusst getrennt – das kann ein echter Unterschied sein.")
print("Merksatz: Rohdaten immer unverändert sichern, vereinheitlichen nur für Vergleich und Zählung.")
