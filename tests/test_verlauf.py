import sqlite3
from contextlib import closing
from datetime import datetime

import pytest

from werkstatt.verlauf import (
    als_csv, als_kopie_oeffnen, anzahl_zeilen, beispiel_nachrichten_erzeugen,
    beispiel_verlauf_erzeugen, besuche, meistbesucht, nur_lesend_oeffnen, spalten,
    suchbegriffe, tabellen,
)
from werkstatt.zeit import UTC, aus_mac


@pytest.fixture()
def history(tmp_path):
    return beispiel_verlauf_erzeugen(tmp_path / "History")


def test_schema(history):
    with closing(nur_lesend_oeffnen(history)) as v:
        assert {"urls", "visits", "keyword_search_terms", "meta"} <= set(tabellen(v))
        assert ("visit_time", "INTEGER") in spalten(v, "visits")
        assert anzahl_zeilen(v)["visits"] == 300
        with pytest.raises(ValueError):
            spalten(v, "visits; DROP TABLE urls")


def test_schreibschutz(history):
    v = nur_lesend_oeffnen(history)
    with pytest.raises(sqlite3.OperationalError):
        v.execute("DELETE FROM visits")
    v.close()


def test_falscher_pfad_legt_nichts_an(tmp_path):
    with pytest.raises(FileNotFoundError):
        nur_lesend_oeffnen(tmp_path / "gibtsnicht")
    assert not (tmp_path / "gibtsnicht").exists()


def test_kopie(history, tmp_path):
    with closing(als_kopie_oeffnen(history, tmp_path / "arbeit")) as v:
        assert anzahl_zeilen(v)["urls"] == 15
    assert (tmp_path / "arbeit" / "History").exists()


def test_besuche_join_und_filter(history):
    with closing(nur_lesend_oeffnen(history)) as v:
        alle = besuche(v)
        forum = besuche(v, "forum.musterstadt")
        zeitraum = besuche(v, von=datetime(2026, 3, 29, tzinfo=UTC), bis=datetime(2026, 3, 30, tzinfo=UTC))
    assert len(alle) == 300
    assert 0 < len(forum) < 300
    assert all("forum.musterstadt" in b["url"] for b in forum)
    assert all(b["zeit_utc"].startswith("2026-03-29") for b in zeitraum)
    assert alle == sorted(alle, key=lambda b: b["webkit_zeit"])


def test_auswertungen(history):
    with closing(nur_lesend_oeffnen(history)) as v:
        top = meistbesucht(v, 3)
        begriffe = suchbegriffe(v)
    assert len(top) == 3 and top[0]["besuche"] >= top[1]["besuche"]
    assert "iban prüfen" in [b["begriff"] for b in begriffe]


def test_csv(history, tmp_path):
    with closing(nur_lesend_oeffnen(history)) as v:
        datei = als_csv(besuche(v, "onlinebank"), tmp_path / "bank.csv")
    text = datei.read_text(encoding="utf-8-sig")
    assert text.splitlines()[0] == "besuch_id;zeit_utc;webkit_zeit;url;titel;dauer_s"


def test_nachrichten_mit_mac_zeit(tmp_path):
    with closing(nur_lesend_oeffnen(beispiel_nachrichten_erzeugen(tmp_path / "n.db"))) as v:
        zeilen = v.execute("SELECT datum FROM nachrichten ORDER BY id").fetchall()
    assert aus_mac(zeilen[2]["datum"]) == datetime(2026, 3, 29, 1, 5, tzinfo=UTC)   # 03:05 MESZ
