"""Zusatz: die ganze Auswertungskette in einem Durchlauf.

    API abfragen → Merkmale per Regex → in SQLite ablegen (SQLAlchemy) → mit pandas auswerten

Aufruf (Übungsserver läuft in einem zweiten Terminal):

    python -m werkstatt.kette --server http://127.0.0.1:8000 --ausgabe ergebnis/

Ohne laufenden Server startet ``--eigener-server`` einen im Hintergrund.
Die Bausteine erklärt das Handbuch in den Kapiteln 4, 7, 10 und 11.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from werkstatt.abruf import ApiClient, logging_einrichten
from werkstatt.muster import merkmale_finden
from werkstatt.sammlung import beitrag_speichern, quelle_holen, verbinden
from werkstatt.testserver import API_SCHLUESSEL, starte_im_hintergrund
from werkstatt.zeit import BERLIN

log = logging.getLogger("werkstatt.kette")


def schritt_1_abholen(server: str, schluessel: str):
    """Schritt 1: alle Beiträge über die API abholen."""
    with ApiClient(server, schluessel) as api:
        beitraege = api.beitraege()
    log.info("%d Beiträge abgeholt", len(beitraege))
    return beitraege


def schritt_2_und_3_speichern(beitraege, db_url: str, server: str):
    """Schritte 2 und 3: Merkmale suchen und alles in der Sammlung ablegen."""
    engine = verbinden(db_url)
    anzahl_merkmale = 0
    with Session(engine) as sitzung:
        quelle = quelle_holen(sitzung, "Stadtgespräch Musterstadt (API)", server)
        for beitrag in beitraege:
            merkmale = merkmale_finden(beitrag.text)
            anzahl_merkmale += len(merkmale)
            beitrag_speichern(sitzung, quelle, beitrag, merkmale)
        sitzung.commit()
    log.info("%d Merkmal-Funde gespeichert", anzahl_merkmale)
    return engine


SQL_FUNDE = """
SELECT b.extern_id AS beitrag, b.autor, b.zeit, m.art, m.wert, m.gueltig
FROM beitrag b
JOIN fund f    ON f.beitrag_id = b.id
JOIN merkmal m ON m.id = f.merkmal_id
"""


def schritt_4_auswerten(engine) -> dict[str, pd.DataFrame]:
    """Schritt 4: mit pandas auswerten."""
    funde = pd.read_sql_query(SQL_FUNDE, engine)
    # SQLite kennt keine Zeitzonen – beim Lesen wieder als UTC kennzeichnen, dann Ortszeit
    funde["zeit"] = pd.to_datetime(funde["zeit"], utc=True).dt.tz_convert(BERLIN)
    funde["tag"] = funde["zeit"].dt.date
    funde["gueltig"] = funde["gueltig"].astype(bool)

    uebersicht = funde.groupby("art").agg(funde=("wert", "size"), verschiedene=("wert", "nunique"))
    konten = (funde[funde["art"] == "iban"]
              .groupby(["wert", "gueltig"], as_index=False)
              .agg(beitraege=("beitrag", "nunique"), autoren=("autor", lambda s: ", ".join(sorted(set(s)))),
                   erster=("zeit", "min"), letzter=("zeit", "max"))
              .sort_values("beitraege", ascending=False))
    verlauf = pd.crosstab(funde["tag"], funde["art"])
    # Excel kann keine Zeitzonen speichern → für den Export als Text
    for tabelle in (konten,):
        for spalte in ("erster", "letzter"):
            tabelle[spalte] = tabelle[spalte].dt.strftime("%d.%m.%Y %H:%M")
    return {"Übersicht": uebersicht, "Konten": konten, "Verlauf je Tag": verlauf,
            "Alle Funde": funde.assign(zeit=funde["zeit"].dt.strftime("%d.%m.%Y %H:%M"))}


def ausfuehren(server: str, schluessel: str, ausgabe: Path) -> dict[str, pd.DataFrame]:
    ausgabe.mkdir(parents=True, exist_ok=True)
    datenbank = ausgabe / "sammlung.db"
    datenbank.unlink(missing_ok=True)            # jeder Lauf beginnt frisch
    beitraege = schritt_1_abholen(server, schluessel)
    engine = schritt_2_und_3_speichern(beitraege, f"sqlite:///{datenbank}", server)
    tabellen = schritt_4_auswerten(engine)
    engine.dispose()
    bericht = ausgabe / "bericht.xlsx"
    with pd.ExcelWriter(bericht, engine="openpyxl") as schreiber:
        for name, tabelle in tabellen.items():
            tabelle.to_excel(schreiber, sheet_name=name, index=name in ("Übersicht", "Verlauf je Tag"))
    log.info("Bericht geschrieben: %s", bericht)
    return tabellen


def main() -> None:
    parser = argparse.ArgumentParser(description="Auswertungskette: API → Regex → SQLite → pandas")
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    parser.add_argument("--schluessel", default=API_SCHLUESSEL)
    parser.add_argument("--ausgabe", type=Path, default=Path("ergebnis"))
    parser.add_argument("--eigener-server", action="store_true",
                        help="Übungsserver im Hintergrund starten statt --server zu nutzen")
    args = parser.parse_args()
    logging_einrichten()
    server = args.server
    if args.eigener_server:
        _, server = starte_im_hintergrund()
    tabellen = ausfuehren(server, args.schluessel, args.ausgabe)
    print()
    print(tabellen["Übersicht"].to_string())
    print()
    print(tabellen["Konten"][["wert", "gueltig", "beitraege"]].to_string(index=False))


if __name__ == "__main__":
    main()
