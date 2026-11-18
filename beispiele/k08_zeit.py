"""Kapitel 8: ein Zeitpunkt in vielen Formaten."""
from werkstatt.zeit import aus_mac, aus_unix, aus_webkit, einheit_raten, formatiert

for wert in (1774747800, 1774747800000, 1774747800000000):
    einheit = einheit_raten(wert)
    print(f"{wert:>20}  {einheit:3} → {formatiert(aus_unix(wert, einheit))}")
print(f"{13419221400000000:>20}  webkit → {formatiert(aus_webkit(13419221400000000))}")
print(f"{796440600:>20}  mac → {formatiert(aus_mac(796440600))}")
