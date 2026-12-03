"""Tests der Oberfläche in gui/: Logik ohne Qt, Fenster offscreen ohne Bildschirm.

Die Tests mit Fenster brauchen PySide6 (``pip install -e ".[gui]"``). Fehlt es,
überspringt pytest sie. ``QT_QPA_PLATFORM=offscreen`` lässt Qt ohne Fenstersystem
zeichnen, so laufen die Tests auch per SSH, in Docker oder in einer CI.
Dialoge werden abgefangen, weil ein modaler Dialog den Test sonst anhält.
→ Handbuch 12 „Starten und Testen“
"""

import logging
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gui"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import kern  # noqa: E402  (liegt in gui/, nicht im Paket werkstatt)


# ---------------------------------------------------------------------------
# Logik ohne Qt
# ---------------------------------------------------------------------------

def test_zeiten_umrechnen():
    zeilen = kern.zeiten_umrechnen("1774747800\n\n1774747800000\nkeine Zahl",
                                   "automatisch erkennen")
    assert len(zeilen) == 3                              # Leerzeile übersprungen
    assert zeilen[0]["ortszeit"] == "29.03.2026 03:30:00 CEST"
    assert zeilen[0]["utc"] == "29.03.2026 01:30:00 UTC"
    assert zeilen[1]["format"] == "automatisch: ms"
    assert not zeilen[2]["ok"] and zeilen[2]["hinweis"] == "keine Zahl"


def test_apple_zeit_und_zu_grosser_wert():
    apple, riesig = kern.zeiten_umrechnen("796440600,5\n9" + "9" * 30,
                                         "Apple (s seit 2001)")
    assert apple["ortszeit"] == "29.03.2026 03:30:00 CEST"
    assert not riesig["ok"] and "Zeitraum" in riesig["hinweis"]


def test_vorgang_sichern(tmp_path, monkeypatch):
    monkeypatch.setenv("WERKSTATT_ABLAGE", str(tmp_path))
    ordner = kern.vorgang_sichern("probe", "Eingabe", [{"a": 1, "b": "x"}])
    assert ordner.parent == tmp_path and ordner.name.endswith("Z_probe")
    summen = (ordner / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    assert [z.split("  ")[1] for z in summen] == ["eingabe.txt", "probe.csv"]
    assert summen[0].split()[0] == kern.sha256(ordner / "eingabe.txt")


# ---------------------------------------------------------------------------
# Fenster offscreen
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6.QtWidgets", reason="PySide6 nicht installiert")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def fenster(app, tmp_path, monkeypatch):
    """Echtes Hauptfenster mit Wegwerf-Ablage; Dialoge landen in ``meldungen``."""
    from PySide6.QtWidgets import QMessageBox

    import oberflaeche
    monkeypatch.setenv("WERKSTATT_ABLAGE", str(tmp_path))
    meldungen = []
    def info(*args, **kwargs):
        meldungen.append(("info", args[2]))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(info))
    monkeypatch.setattr(QMessageBox, "exec",
                        lambda self: meldungen.append(("fehler", self.text())))
    vorher = list(logging.getLogger().handlers)
    f = oberflaeche.Hauptfenster()
    f.meldungen = meldungen
    f.show()
    yield f
    f.close()
    for handler in logging.getLogger().handlers[:]:   # eigene Handler wieder lösen
        if handler not in vorher:
            logging.getLogger().removeHandler(handler)
            handler.close()


def klicken(fenster, text):
    """Den Knopf mit dieser Beschriftung im aktuellen Reiter anklicken."""
    from PySide6.QtWidgets import QPushButton
    seite = fenster.reiter.currentWidget()
    knopf, = [k for k in seite.findChildren(QPushButton) if k.text() == text]
    knopf.click()


def warten(app, fenster, sekunden=30):
    """Ereignisschleife laufen lassen, bis der Arbeiter-Thread fertig ist.

    Ohne processEvents kämen die Signale des Arbeiters nie an: Sie liegen als
    Ereignisse in der Warteschlange des GUI-Threads.
    """
    ende = time.monotonic() + sekunden
    while fenster.beschaeftigt and time.monotonic() < ende:
        app.processEvents()
        time.sleep(0.02)
    app.processEvents()
    assert not fenster.beschaeftigt, "Zeitüberschreitung"


def test_drei_reiter(fenster):
    namen = [fenster.reiter.tabText(i) for i in range(fenster.reiter.count())]
    assert namen == ["Merkmale aus Text", "Zeitstempel umrechnen", "Browserverlauf"]


def test_merkmale(fenster):
    from PySide6.QtCore import Qt
    fenster.eingabe.setPlainText(
        "Spenden an DE89370400440532013000 oder DE98370400440532013000, "
        "Tel. 0221/7654321, hilfe-12@example.com, @kiezkater")
    klicken(fenster, "Merkmale suchen")
    modell = fenster.merkmale_modell
    assert modell.rowCount() == 5
    rot = [i for i in range(5) if modell.index(i, 0).data(Qt.ForegroundRole)]
    assert len(rot) == 1                                 # nur die falsche IBAN
    klicken(fenster, "Ergebnis sichern")
    assert fenster.meldungen[-1][0] == "info"
    assert (fenster.letzter_ordner / "SHA256SUMS").exists()


def test_zeitstempel(fenster):
    fenster.reiter.setCurrentIndex(1)
    fenster.zeit_format.setCurrentText("Chrome/WebKit (µs seit 1601)")
    fenster.zeit_eingabe.setPlainText("13419221400000000\nabc")
    klicken(fenster, "Umrechnen")
    assert fenster.zeit_modell.zeilen[0]["ortszeit"] == "29.03.2026 03:30:00 CEST"
    assert fenster.zeit_info.text() == "2 Werte, 1 nicht umrechenbar"
    klicken(fenster, "Ergebnis sichern")
    assert (fenster.letzter_ordner / "zeit.csv").exists()


def test_verlauf_im_thread(app, fenster):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTableView
    fenster.reiter.setCurrentIndex(2)
    klicken(fenster, "Beispieldatei")
    fenster.verlauf_filter.setText("onlinebank")
    fenster.knopf_verlauf.click()
    assert fenster.beschaeftigt and not fenster.knopf_verlauf.isEnabled()
    warten(app, fenster)
    assert fenster.knopf_verlauf.isEnabled()
    assert 0 < fenster.verlauf_modell.rowCount() < 300
    assert (fenster.letzter_ordner / "besuche.csv").exists()
    # Sortieren über den Proxy: numerisch nach Rohwert (UserRole)
    ansicht = fenster.reiter.widget(2).findChild(QTableView)
    ansicht.sortByColumn(3, Qt.DescendingOrder)
    groesste = max(z["dauer_s"] for z in fenster.verlauf_modell.zeilen)
    assert int(ansicht.model().index(0, 3).data()) == groesste


def test_fehlerdialog(app, fenster, tmp_path):
    fenster.verlauf_pfad.setText(str(tmp_path / "gibt_es_nicht"))
    fenster.knopf_verlauf.click()
    warten(app, fenster)
    art, text = fenster.meldungen[-1]
    assert art == "fehler" and "FileNotFoundError" in text
    assert fenster.knopf_verlauf.isEnabled()             # bleibt bedienbar


def test_protokoll_im_fenster(app, fenster):
    fenster.zeit_eingabe.setPlainText("1774747800")
    fenster.reiter.setCurrentIndex(1)
    klicken(fenster, "Umrechnen")
    klicken(fenster, "Ergebnis sichern")
    app.processEvents()
    protokoll = fenster.protokoll.toPlainText()
    assert "1 Zeitstempel umgerechnet" in protokoll and "SHA-256" in protokoll
    assert fenster.logdatei.read_text(encoding="utf-8").count("SHA-256") >= 2
