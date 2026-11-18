"""Kapitel 11: Hinweise bereinigen, mit der Bankauskunft verbinden, auswerten."""
from werkstatt.auswertung import (
    bankauskunft_einlesen, beispieldateien_erzeugen, bericht_schreiben, hinweise_bereinigen,
    hinweise_einlesen, je_konto, mit_bankauskunft, ohne_auskunft,
)

csv, xlsx = beispieldateien_erzeugen("daten")
roh = hinweise_einlesen(csv)
print(roh.head(3).to_string(), "\n")
hinweise = hinweise_bereinigen(roh)
zusammen = mit_bankauskunft(hinweise, bankauskunft_einlesen(xlsx))
konten = je_konto(zusammen)
print(konten.to_string(index=False), "\n")
print("Ohne Bankauskunft:\n", ohne_auskunft(zusammen).to_string(index=False))
print(bericht_schreiben({"Konten": konten, "Hinweise": zusammen.drop(columns="_merge")},
                        "ergebnis/hinweise.xlsx"))
