from datetime import timezone

import pytest
import requests

from werkstatt.abruf import AbrufFehler, ApiClient, Beitrag, beitrag_holen


def test_beitrag_holen(server_url, schluessel):
    daten = beitrag_holen(server_url, 1, schluessel)
    assert daten["id"] == 1
    assert set(daten) == {"id", "thema_id", "autor", "zeit_ms", "text", "antworten"}


def test_beitrag_holen_fehler(server_url):
    with pytest.raises(requests.HTTPError):
        beitrag_holen(server_url, 1, "falsch")


def test_aus_json():
    b = Beitrag.aus_json({"id": "7", "thema_id": 2, "autor": "x", "zeit_ms": 1774598400000, "text": "t"})
    assert b.id == 7 and b.antworten == 0
    assert b.zeit.tzinfo is timezone.utc
    assert b.zeit.isoformat() == "2026-03-27T08:00:00+00:00"


def test_seiten_und_cursor_liefern_dasselbe(server_url, schluessel):
    with ApiClient(server_url, schluessel) as api:
        seiten = list(api.alle_seiten(pro_seite=25))
        cursor = list(api.alle_mit_cursor(limit=25))
    assert len(seiten) == len(cursor) == 120
    assert [b["id"] for b in seiten] == [b["id"] for b in cursor]


def test_filter_nach_thema(server_url, schluessel):
    with ApiClient(server_url, schluessel) as api:
        assert all(b["thema_id"] == 2 for b in api.alle_seiten(thema=2))


def test_backoff_uebersteht_rate_limit(strenger_server, schluessel):
    with ApiClient(strenger_server, schluessel, grundpause=0.2) as api:
        alle = list(api.alle_seiten(pro_seite=10))   # 12 Seiten > 5 je Sekunde
    assert len(alle) == 120


def test_wiederholung_bei_503(strenger_server, schluessel):
    with ApiClient(strenger_server, schluessel, grundpause=0.05) as api:
        assert api.get_json("/api/v1/stoerung") == {"status": "ok"}


def test_aufgeben_nach_max_versuchen(strenger_server, schluessel):
    with ApiClient(strenger_server, schluessel, grundpause=0.01, max_versuche=2) as api:
        with pytest.raises(AbrufFehler):
            api.get_json("/api/v1/stoerung")


def test_timeout_wird_wiederholt_und_scheitert(server_url, schluessel):
    with ApiClient(server_url, schluessel, timeout=0.3, max_versuche=2, grundpause=0.01) as api:
        with pytest.raises(AbrufFehler):
            api.get_json("/api/v1/langsam", sekunden=2)


def test_401_wird_nicht_wiederholt(server_url):
    with ApiClient(server_url, "falsch") as api:
        with pytest.raises(requests.HTTPError):
            api.get_json("/api/v1/themen")


def test_melden(server_url, schluessel):
    with ApiClient(server_url, schluessel) as api:
        assert api.melden(5, "Verdacht auf Spendenbetrug")["beitrag_id"] == 5


def test_beitraege_als_objekte(server_url, schluessel):
    with ApiClient(server_url, schluessel) as api:
        beitraege = api.beitraege()
    assert len(beitraege) == 120
    assert isinstance(beitraege[0], Beitrag)
