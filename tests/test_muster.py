import pytest

from werkstatt.daten import erzeuge_daten
from werkstatt.muster import (
    EMAIL, HANDLE, IBAN, TELEFON, iban_gueltig, iban_normalisieren, merkmale_finden,
)


@pytest.mark.parametrize("text, erwartet", [
    ("Infos an hilfe-12@example.com.", "hilfe-12@example.com"),
    ("Mail: spenden.musterstadt@example.net, danke", "spenden.musterstadt@example.net"),
])
def test_email(text, erwartet):
    assert EMAIL.search(text).group(0) == erwartet


@pytest.mark.parametrize("text, normalisiert", [
    ("Rückruf unter 030 1234567.", "+49301234567"),
    ("Tel. 0221/7654321", "+492217654321"),
    ("Handy 0151-234 5678", "+491512345678"),
    ("international +49 30 1234567", "+49301234567"),
    ("oder +49 (89) 7654321", "+49897654321"),
    ("auch 0049 170 1234567", "+491701234567"),
])
def test_telefon(text, normalisiert):
    treffer = [m for m in merkmale_finden(text) if m.art == "telefon"]
    assert [m.wert for m in treffer] == [normalisiert]


def test_iban_schreibweisen():
    for text in ["DE89370400440532013000", "DE89 3704 0044 0532 0130 00", "de89370400440532013000"]:
        treffer = IBAN.search(f"Konto: {text}, danke")
        assert iban_normalisieren(treffer.group(0)) == "DE89370400440532013000"


def test_iban_pruefung():
    assert iban_gueltig("DE89 3704 0044 0532 0130 00")
    assert not iban_gueltig("DE98370400440532013000")   # Ziffern vertauscht
    assert not iban_gueltig("DE8937040044")              # zu kurz


def test_handle_nicht_in_email():
    assert [t["name"] for t in HANDLE.finditer("Fragt @kiezkater oder a@example.org")] == ["kiezkater"]


def test_keine_telefonnummer_in_iban():
    merkmale = merkmale_finden("Spenden an DE89 3704 0044 0532 0130 00")
    assert [m.art for m in merkmale] == ["iban"]


def test_gierig_und_genuegsam():
    import re
    html = "<b>eins</b> und <b>zwei</b>"
    assert re.findall(r"<b>(.*)</b>", html) == ["eins</b> und <b>zwei"]
    assert re.findall(r"<b>(.*?)</b>", html) == ["eins", "zwei"]


def test_alle_forumsdaten():
    _, _, beitraege = erzeuge_daten()
    merkmale = [m for b in beitraege for m in merkmale_finden(b.text)]
    ibans = {m.wert for m in merkmale if m.art == "iban"}
    assert len(ibans) == 5                                  # 4 echte + 1 mit Zahlendreher
    assert sum(1 for i in ibans if not iban_gueltig(i)) == 1
    assert {m.art for m in merkmale} == {"email", "iban", "telefon", "handle"}
    assert all(m.wert.startswith("+49") for m in merkmale if m.art == "telefon")
