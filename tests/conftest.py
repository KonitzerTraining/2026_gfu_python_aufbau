"""Gemeinsame Bausteine der Tests: ein Übungsserver je Testlauf."""

import pytest

from werkstatt.testserver import API_SCHLUESSEL, starte_im_hintergrund


@pytest.fixture(scope="session")
def server_url():
    """Übungsserver mit großzügigem Rate-Limit – für alle Tests außer dem Limit-Test."""
    server, url = starte_im_hintergrund(limit_pro_sekunde=1000)
    yield url
    server.shutdown()
    server.server_close()


@pytest.fixture()
def strenger_server():
    """Frischer Server mit 5 Anfragen je Sekunde und frischem Störungszähler."""
    server, url = starte_im_hintergrund(limit_pro_sekunde=5)
    yield url
    server.shutdown()
    server.server_close()


@pytest.fixture()
def schluessel():
    return API_SCHLUESSEL
