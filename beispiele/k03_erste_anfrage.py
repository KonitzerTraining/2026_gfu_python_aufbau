"""Kapitel 3: eine Anfrage, eine Antwort. Vorher: python -m werkstatt.testserver"""
import requests

SERVER = "http://127.0.0.1:8000"
KOPF = {"X-API-Key": "schulung-2026"}

antwort = requests.get(f"{SERVER}/api/v1/beitraege/42", headers=KOPF, timeout=10)
print("Status:      ", antwort.status_code, antwort.reason)
print("Content-Type:", antwort.headers["Content-Type"])
beitrag = antwort.json()                      # dict
print("Autor:       ", beitrag["autor"])
print("Text:        ", beitrag["text"][:60], "…")

ohne = requests.get(f"{SERVER}/api/v1/beitraege/42", timeout=10)
print("Ohne Schlüssel:", ohne.status_code, ohne.json()["fehler"])
