from datetime import datetime

import pytest

from werkstatt.zeit import (
    BERLIN, UTC, aus_mac, aus_unix, aus_webkit, automatisch, einheit_raten, formatiert,
    lokal_nach_utc, nach_mac, nach_webkit, ortszeit,
)

ZIEL = datetime(2026, 3, 29, 1, 30, tzinfo=UTC)    # 03:30 MESZ, kurz nach der Umstellung


@pytest.mark.parametrize("wert, einheit", [
    (1774747800, "s"), (1774747800000, "ms"), (1774747800000000, "us"),
])
def test_unix_einheiten(wert, einheit):
    assert einheit_raten(wert) == einheit
    assert aus_unix(wert, einheit) == ZIEL


def test_webkit_hin_und_zurueck():
    assert aus_webkit(nach_webkit(ZIEL)) == ZIEL
    assert nach_webkit(ZIEL) == (1774747800 + 11644473600) * 1_000_000
    assert einheit_raten(nach_webkit(ZIEL)) == "webkit"
    assert automatisch(nach_webkit(ZIEL)) == ZIEL


def test_mac_zeit():
    assert aus_mac(0) == datetime(2001, 1, 1, tzinfo=UTC)
    assert aus_mac(nach_mac(ZIEL)) == ZIEL


def test_sommerzeit():
    vorher = ortszeit(datetime(2026, 3, 29, 0, 30, tzinfo=UTC))
    nachher = ortszeit(ZIEL)
    assert (vorher.hour, vorher.tzname()) == (1, "CET")
    assert (nachher.hour, nachher.tzname()) == (3, "CEST")
    assert formatiert(ZIEL) == "29.03.2026 03:30:00 CEST"


def test_lokal_nach_utc():
    assert lokal_nach_utc("15.01.2026 12:00") == datetime(2026, 1, 15, 11, 0, tzinfo=UTC)
    assert lokal_nach_utc("15.07.2026 12:00") == datetime(2026, 7, 15, 10, 0, tzinfo=UTC)


def test_doppelte_stunde_im_herbst():
    erste = datetime(2026, 10, 25, 2, 30, tzinfo=BERLIN)
    zweite = datetime(2026, 10, 25, 2, 30, fold=1, tzinfo=BERLIN)
    assert (zweite.astimezone(UTC) - erste.astimezone(UTC)).total_seconds() == 3600


def test_naive_zeit_wird_abgelehnt():
    with pytest.raises(ValueError):
        ortszeit(datetime(2026, 3, 29, 1, 30))
