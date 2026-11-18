"""Kapitel 4: Seiten in einer schnellen Schleife abholen – und am Rate-Limit scheitern."""
import requests

SERVER = "http://127.0.0.1:8000"
sitzung = requests.Session()
sitzung.headers["X-API-Key"] = "schulung-2026"

seite = 1
while True:
    antwort = sitzung.get(f"{SERVER}/api/v1/beitraege", params={"seite": seite, "pro_seite": 10}, timeout=10)
    print(f"Seite {seite:2}: {antwort.status_code}")
    if antwort.status_code != 200:
        print("Abbruch:", antwort.json()["fehler"], "| Retry-After:", antwort.headers.get("Retry-After"))
        break
    daten = antwort.json()
    if daten["seite"] >= daten["seiten"]:
        break
    seite += 1
