import requests


def test_startseite_und_robots(server_url):
    assert "Stadtgespräch" in requests.get(server_url + "/", timeout=5).text
    robots = requests.get(server_url + "/robots.txt", timeout=5).text
    assert "Disallow: /forum/mitglied/" in robots


def test_api_ohne_schluessel_401(server_url):
    antwort = requests.get(server_url + "/api/v1/themen", timeout=5)
    assert antwort.status_code == 401
    assert "fehler" in antwort.json()


def test_api_mit_schluessel(server_url, schluessel):
    antwort = requests.get(server_url + "/api/v1/themen", headers={"X-API-Key": schluessel}, timeout=5)
    assert antwort.status_code == 200
    assert antwort.headers["Content-Type"].startswith("application/json")
    assert len(antwort.json()) == 5


def test_echo_zeigt_parameter(server_url, schluessel):
    daten = requests.get(server_url + "/api/v1/echo", params={"q": "tierheim", "seite": 2},
                         headers={"X-API-Key": schluessel}, timeout=5).json()
    assert daten["parameter"] == {"q": "tierheim", "seite": "2"}


def test_unbekannter_beitrag_404(server_url, schluessel):
    antwort = requests.get(server_url + "/api/v1/beitraege/9999", headers={"X-API-Key": schluessel}, timeout=5)
    assert antwort.status_code == 404


def test_rate_limit_429(strenger_server, schluessel):
    codes = [requests.get(strenger_server + "/api/v1/themen", headers={"X-API-Key": schluessel},
                          timeout=5).status_code for _ in range(8)]
    assert 429 in codes
    antwort = requests.get(strenger_server + "/api/v1/themen", headers={"X-API-Key": schluessel}, timeout=5)
    if antwort.status_code == 429:
        assert antwort.headers["Retry-After"] == "1"


def test_post_meldung(server_url, schluessel):
    antwort = requests.post(server_url + "/api/v1/meldungen", json={"beitrag_id": 3, "grund": "Test"},
                            headers={"X-API-Key": schluessel}, timeout=5)
    assert antwort.status_code == 201
    assert antwort.json()["status"] == "eingegangen"
    falsch = requests.post(server_url + "/api/v1/meldungen", json={"grund": "ohne ID"},
                           headers={"X-API-Key": schluessel}, timeout=5)
    assert falsch.status_code == 400
