"""Kapitel 9: fiktiven Browserverlauf erzeugen, schreibgeschützt öffnen, abfragen, exportieren."""
from contextlib import closing

from werkstatt.verlauf import (
    als_csv, anzahl_zeilen, beispiel_verlauf_erzeugen, besuche, meistbesucht, nur_lesend_oeffnen,
)

pfad = beispiel_verlauf_erzeugen("daten/History")
with closing(nur_lesend_oeffnen(pfad)) as db:
    print("Tabellen:", anzahl_zeilen(db))
    for zeile in meistbesucht(db, 3):
        print(f"{zeile['besuche']:3}  {zeile['url']}")
    bank = besuche(db, "onlinebank")
    print(f"\n{len(bank)} Besuche beim Onlinebanking, der erste:", bank[0])
    print("Export:", als_csv(bank, "ergebnis/onlinebank.csv"))
