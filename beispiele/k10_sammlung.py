"""Kapitel 10: Beiträge und Merkmale in einer eigenen SQLite-Sammlung ablegen."""
from sqlalchemy.orm import Session

from werkstatt.abruf import ApiClient
from werkstatt.muster import merkmale_finden
from werkstatt.sammlung import beitrag_speichern, haeufigste_merkmale, quelle_holen, verbinden

engine = verbinden("sqlite:///ergebnis/sammlung.db")
with ApiClient("http://127.0.0.1:8000", "schulung-2026") as api, Session(engine) as sitzung:
    quelle = quelle_holen(sitzung, "Forum-API", api.basis_url)
    for beitrag in api.beitraege():
        beitrag_speichern(sitzung, quelle, beitrag, merkmale_finden(beitrag.text))
    sitzung.commit()
    for wert, anzahl in haeufigste_merkmale(sitzung, "iban"):
        print(f"{anzahl:3}  {wert}")
