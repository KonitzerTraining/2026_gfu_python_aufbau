"""Kapitel 7: Merkmale aus einem Text ziehen."""
from werkstatt.muster import merkmale_finden

text = ("Dringend! Spenden an de89 3704 0044 0532 0130 00 oder DE98370400440532013000. "
        "Rückfragen: 0221/7654321, +49 (30) 1234567 oder hilfe-12@example.com. Infos bei @kiezkater.")
for m in merkmale_finden(text):
    print(f"{m.art:8} {m.wert:26} gültig={m.gueltig!s:5}  roh: {m.roh}")
