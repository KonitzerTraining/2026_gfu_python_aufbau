from werkstatt.daten import erzeuge_daten, iban_pruefziffer
from werkstatt.muster import iban_gueltig


def test_daten_sind_immer_gleich():
    assert erzeuge_daten() == erzeuge_daten()


def test_umfang_und_reihenfolge():
    themen, mitglieder, beitraege = erzeuge_daten()
    assert len(themen) == 5
    assert len(beitraege) == 120
    assert [b.id for b in beitraege] == list(range(1, 121))
    assert all(a.zeit_ms <= b.zeit_ms for a, b in zip(beitraege, beitraege[1:]))
    assert sum(m.beitraege for m in mitglieder) == 120


def test_pruefziffer_bekanntes_beispiel():
    # Beispiel-IBAN aus vielen Dokumentationen: DE89 3704 0044 0532 0130 00
    assert iban_pruefziffer("37040044", "0532013000") == "89"
    assert iban_gueltig("DE89370400440532013000")


def test_nur_fiktive_kontakte():
    _, _, beitraege = erzeuge_daten()
    text = " ".join(b.text for b in beitraege)
    assert "@example." in text
    for domain in ("gmail", "web.de", "gmx", "t-online"):
        assert domain not in text
