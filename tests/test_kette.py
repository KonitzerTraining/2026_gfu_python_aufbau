import pandas as pd

from werkstatt.kette import ausfuehren


def test_kette(server_url, schluessel, tmp_path):
    tabellen = ausfuehren(server_url, schluessel, tmp_path)
    assert (tmp_path / "sammlung.db").exists()
    with pd.ExcelFile(tmp_path / "bericht.xlsx") as excel:
        assert set(excel.sheet_names) == {"Übersicht", "Konten", "Verlauf je Tag", "Alle Funde"}
    konten = tabellen["Konten"]
    assert len(konten) == 5
    assert konten["gueltig"].sum() == 4
    assert set(tabellen["Übersicht"].index) == {"email", "handle", "iban", "telefon"}
