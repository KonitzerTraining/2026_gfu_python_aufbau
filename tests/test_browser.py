"""Playwright-Tests: laufen nur, wenn Chromium installiert ist
(``python -m playwright install chromium``)."""

import pytest

pytest.importorskip("playwright")
from playwright.sync_api import Error as PlaywrightError, sync_playwright  # noqa: E402

from werkstatt.browser import live_seite_auslesen  # noqa: E402


def _chromium_da() -> bool:
    try:
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except PlaywrightError:
        return False


pytestmark = [pytest.mark.browser,
              pytest.mark.skipif(not _chromium_da(), reason="Chromium für Playwright fehlt")]


def test_requests_sieht_keine_beitraege(server_url):
    import requests
    html = requests.get(server_url + "/live/", timeout=5).text
    assert 'class="beitrag"' not in html


def test_alles_per_klick(server_url, tmp_path):
    beitraege = live_seite_auslesen(server_url, sicherung=tmp_path)
    assert len(beitraege) == 120
    assert [b["id"] for b in beitraege] == list(range(1, 121))
    for name in ("live.png", "live.html", "live.json"):
        assert (tmp_path / name).exists()


def test_alles_per_scrollen(server_url):
    assert len(live_seite_auslesen(server_url, scrollen=True)) == 120
