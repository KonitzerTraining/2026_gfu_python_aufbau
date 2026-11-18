"""Kapitel 6: dynamische Seite mit Playwright auslesen und sichern."""
from pathlib import Path

import requests

from werkstatt.browser import live_seite_auslesen

SERVER = "http://127.0.0.1:8000"
html = requests.get(f"{SERVER}/live/", timeout=10).text
print("requests findet Beiträge:", html.count('class="beitrag"'))

beitraege = live_seite_auslesen(SERVER, sicherung=Path("sicherung"))
print("Playwright findet Beiträge:", len(beitraege))
print("Gesichert:", sorted(p.name for p in Path("sicherung").iterdir()))
