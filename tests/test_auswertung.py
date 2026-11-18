import pandas as pd
import pytest

from werkstatt.auswertung import (
    aus_sqlite, bankauskunft_einlesen, beispieldateien_erzeugen, bericht_schreiben,
    betrag_als_zahl, hinweise_bereinigen, hinweise_einlesen, je_konto, je_tag_und_kanal,
    mit_bankauskunft, ohne_auskunft,
)
from werkstatt.verlauf import beispiel_verlauf_erzeugen


@pytest.fixture()
def dateien(tmp_path):
    return beispieldateien_erzeugen(tmp_path)


def test_betrag():
    assert betrag_als_zahl("50,00 €") == 50.0
    assert betrag_als_zahl("1.250,50 €") == 1250.5
    assert betrag_als_zahl("20 EUR") == 20.0


def test_datum_einlesen():
    from werkstatt.auswertung import datum_einlesen
    werte = datum_einlesen(pd.Series(["05.04.2026", "05.04.26", "2026-04-05", "Ostern"]))
    assert list(werte[:3].dt.strftime("%Y-%m-%d")) == ["2026-04-05"] * 3
    assert pd.isna(werte[3])


def test_bereinigen(dateien):
    roh = hinweise_einlesen(dateien[0])
    assert len(roh) == 42
    sauber = hinweise_bereinigen(roh)
    assert len(sauber) == 40                                  # zwei Doppelte entfernt
    assert set(sauber["kanal"]) <= {"Telefon", "E-Mail", "Online", "Brief"}
    assert sauber["eingang"].dtype.kind == "M"
    assert sauber["eingang"].between("2026-03-20", "2026-04-05").all()
    assert sauber["iban"].isna().sum() == 3                   # Nr. 13, 26, 39 ohne IBAN
    assert sauber["iban"].dropna().str.match(r"^DE\d{20}$").all()


def test_zusammenfuehren_und_gruppieren(dateien, tmp_path):
    hinweise = hinweise_bereinigen(hinweise_einlesen(dateien[0]))
    zusammen = mit_bankauskunft(hinweise, bankauskunft_einlesen(dateien[1]))
    assert len(zusammen) == len(hinweise)                     # linker Join verliert nichts
    assert not ohne_auskunft(zusammen).empty                  # das vierte Konto fehlt in der Auskunft
    konten = je_konto(zusammen)
    assert konten["hinweise"].sum() == hinweise["iban"].notna().sum()
    kreuz = je_tag_und_kanal(hinweise)
    assert kreuz.to_numpy().sum() == len(hinweise)
    datei = bericht_schreiben({"Konten": konten, "Kanäle": kreuz}, tmp_path / "bericht.xlsx")
    with pd.ExcelFile(datei) as excel:
        assert excel.sheet_names == ["Konten", "Kanäle"]


def test_aus_sqlite(tmp_path):
    history = beispiel_verlauf_erzeugen(tmp_path / "History")
    df = aus_sqlite(history, "SELECT url, visit_count FROM urls WHERE visit_count > ? ORDER BY visit_count DESC",
                    (10,))
    assert list(df.columns) == ["url", "visit_count"]
    assert (df["visit_count"] > 10).all()
