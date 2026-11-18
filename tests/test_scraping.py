import pytest

from werkstatt.scraping import (
    HoeflicherLader, beitraege_auslesen, links_auslesen, naechste_seite, tabelle_auslesen,
    thema_komplett, themen_auslesen,
)


@pytest.fixture()
def lader(server_url):
    with HoeflicherLader(server_url, pause=0) as lader:
        yield lader


def test_themen(lader, server_url):
    themen = themen_auslesen(lader.laden("/forum/"), server_url)
    assert len(themen) == 5
    assert themen[1]["titel"] == "Tierheim Pfotenglück braucht Hilfe"
    assert themen[1]["url"] == server_url + "/forum/thema/2"
    assert sum(t["beitraege"] for t in themen) == 120


def test_beitraege_einer_seite(lader):
    html = lader.laden("/forum/thema/2")
    beitraege = beitraege_auslesen(html)
    assert 1 <= len(beitraege) <= 10
    assert beitraege[0]["zeit"].tzinfo is not None
    assert all(b["text"] for b in beitraege)


def test_naechste_seite(lader, server_url):
    html = lader.laden("/forum/thema/2")
    assert naechste_seite(html, server_url + "/forum/thema/2") == server_url + "/forum/thema/2?seite=2"


def test_thema_komplett(lader, server_url):
    themen = themen_auslesen(lader.laden("/forum/"), server_url)
    alle = thema_komplett(lader, themen[1]["url"])
    assert len(alle) == themen[1]["beitraege"]
    assert len({b["id"] for b in alle}) == len(alle)


def test_tabelle(lader):
    zeilen = tabelle_auslesen(lader.laden("/forum/mitglieder"), "table#mitglieder")
    assert len(zeilen) == 15
    assert set(zeilen[0]) == {"Name", "Mitglied seit", "Beiträge", "Ort"}


def test_links(lader, server_url):
    links = links_auslesen(lader.laden("/"), server_url)
    assert server_url + "/forum/" in links
    assert len(links) == len(set(links))


def test_robots_wird_beachtet(lader):
    with pytest.raises(PermissionError):
        lader.laden("/forum/mitglied/kiezkater")
