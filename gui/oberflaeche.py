"""PySide6-Oberfläche: drei Reiter über werkstatt, Protokoll, Thread für Langes.

Grundregel von Qt: Widgets dürfen nur im GUI-Thread angefasst werden, also in dem
Thread, in dem ``app.exec()`` läuft. Was länger dauert (Browserverlauf kopieren,
hashen, auswerten), läuft in einem eigenen QThread. Dieser Thread ruft nie ein
Widget auf, sondern meldet sich nur über Signale. Qt stellt solche Signale als
Ereignis in die Warteschlange des GUI-Threads (queued connection). Dasselbe Prinzip
nutzt das Protokoll: Der Logging-Handler sendet ein Signal, das Textfeld hängt die
Zeile im GUI-Thread an. → Handbuch 12
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import (QAbstractTableModel, QModelIndex, QObject,
                            QSortFilterProxyModel, Qt, QThread, Signal, Slot)
from PySide6.QtGui import QColor, QFontDatabase, QGuiApplication
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMainWindow,
                               QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QSplitter, QTableView, QTabWidget,
                               QVBoxLayout, QWidget)

import kern
from werkstatt import verlauf

log = logging.getLogger("werkstatt.gui")
ROT = QColor("#c00000")


# ---------------------------------------------------------------------------
# Protokoll: logging → Signal → Textfeld
# ---------------------------------------------------------------------------

class _Sender(QObject):
    """Träger des Signals. Ein logging.Handler kann selbst kein QObject sein."""
    zeile = Signal(int, str)             # Stufe (logging.INFO …), fertige Zeile


class QtProtokoll(logging.Handler):
    """Logging-Handler, der jede Zeile als Signal verschickt (aus jedem Thread).

    ``emit`` läuft in dem Thread, der loggt, oft im Arbeiter-Thread. Ein direkter
    Aufruf von ``appendPlainText`` wäre dort verboten. Das Signal dagegen stellt Qt
    in den GUI-Thread zu, in dem das Textfeld lebt.
    """

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.sender = _Sender()          # im GUI-Thread erzeugt

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.sender.zeile.emit(record.levelno, self.format(record))
        except Exception:                # Logging darf das Programm nie stoppen
            self.handleError(record)


# ---------------------------------------------------------------------------
# Arbeiter im QThread
# ---------------------------------------------------------------------------

class Arbeiter(QObject):
    """Führt eine Funktion aus kern in einem QThread aus.

    Muster „Arbeiter-Objekt plus moveToThread“: Der QThread liefert nur die
    Ereignisschleife, die Arbeit steckt in einem normalen QObject. Ergebnis und
    Fehler gehen ausschließlich über Signale zurück.
    """
    fertig = Signal(object)              # beliebiges Python-Ergebnis
    fehler = Signal(str, str)            # Kurztext für den Dialog, Traceback

    def __init__(self, aufgabe, *args) -> None:
        super().__init__()
        self.aufgabe, self.args = aufgabe, args

    @Slot()
    def ausfuehren(self) -> None:
        try:
            ergebnis = self.aufgabe(*self.args)
        except Exception as f:           # jede Ausnahme soll als Dialog ankommen
            log.error("%s: %s", type(f).__name__, f)
            self.fehler.emit(f"{type(f).__name__}: {f}", traceback.format_exc())
        else:
            self.fertig.emit(ergebnis)


# ---------------------------------------------------------------------------
# Tabellenmodell für eine Liste von dicts
# ---------------------------------------------------------------------------

class ZeilenModell(QAbstractTableModel):
    """Tabellenmodell für ``list[dict]``, so liefert werkstatt seine Daten.

    Die QTableView fragt über ``data()`` nur die sichtbaren Zellen ab. Rollen:
    DisplayRole ist der angezeigte Text, UserRole der Rohwert zum Sortieren,
    ForegroundRole die Schriftfarbe (rot bei Auffälligem).
    """

    def __init__(self, spalten: list[str], rot_wenn=None) -> None:
        super().__init__()
        self.spalten, self.zeilen, self.rot_wenn = spalten, [], rot_wenn

    def setzen(self, zeilen: list[dict]) -> None:
        self.beginResetModel()           # meldet der View: alles neu
        self.zeilen = list(zeilen)
        self.endResetModel()

    def rowCount(self, eltern=QModelIndex()) -> int:          # noqa: N802
        return 0 if eltern.isValid() else len(self.zeilen)

    def columnCount(self, eltern=QModelIndex()) -> int:       # noqa: N802
        return 0 if eltern.isValid() else len(self.spalten)

    def data(self, index, rolle=Qt.DisplayRole):
        zeile = self.zeilen[index.row()]
        wert = zeile.get(self.spalten[index.column()], "")
        if rolle == Qt.DisplayRole:
            if isinstance(wert, bool):
                return "ja" if wert else "NEIN"
            return "" if wert is None else str(wert)
        if rolle == Qt.UserRole:
            return wert
        if rolle == Qt.ForegroundRole and self.rot_wenn and self.rot_wenn(zeile):
            return ROT
        return None

    def headerData(self, nr, richtung, rolle=Qt.DisplayRole):  # noqa: N802
        if rolle == Qt.DisplayRole and richtung == Qt.Horizontal:
            return self.spalten[nr]
        return None


def tabellenansicht(modell: ZeilenModell) -> QTableView:
    """QTableView mit Sortier-Proxy und Spaltenbreite nach jedem Füllen."""
    proxy = QSortFilterProxyModel()
    proxy.setSourceModel(modell)
    proxy.setSortRole(Qt.UserRole)       # Zahlen numerisch sortieren
    ansicht = QTableView()
    ansicht.setModel(proxy)
    ansicht.setSortingEnabled(True)
    ansicht.sortByColumn(-1, Qt.AscendingOrder)   # Reihenfolge der Quelle
    ansicht.setAlternatingRowColors(True)
    ansicht.setSelectionBehavior(QTableView.SelectRows)
    kopf = ansicht.horizontalHeader()
    kopf.setSectionResizeMode(QHeaderView.Interactive)
    kopf.setStretchLastSection(True)
    kopf.setMaximumSectionSize(420)
    ansicht.verticalHeader().setVisible(False)
    modell.modelReset.connect(ansicht.resizeColumnsToContents)
    ansicht.proxy = proxy                # Referenz halten, sonst räumt Python auf
    return ansicht


def ordner_oeffnen(ordner: Path) -> None:
    """Ordner im Dateimanager des Systems öffnen.

    Falle bei PyInstaller unter Linux: Der Starter setzt LD_LIBRARY_PATH auf den
    Programmordner, und Kindprozesse erben das. Ein Dateimanager lädt dann unsere
    Qt-Bibliotheken statt seiner eigenen. PyInstaller sichert den alten Wert in
    LD_LIBRARY_PATH_ORIG, den wir für fremde Programme wiederherstellen.
    """
    if sys.platform == "win32":
        os.startfile(ordner)             # noqa: S606
        return
    umgebung = dict(os.environ)
    if getattr(sys, "frozen", False):
        original = umgebung.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is not None:
            umgebung["LD_LIBRARY_PATH"] = original
        else:
            umgebung.pop("LD_LIBRARY_PATH", None)
    befehl = ["open"] if sys.platform == "darwin" else ["xdg-open"]
    try:
        subprocess.Popen([*befehl, str(ordner)], env=umgebung)
    except OSError:
        QMessageBox.information(None, "Ablage", f"Ergebnisse liegen in\n{ordner}")


def knopfzeile(*knoepfe: tuple[str, object]) -> tuple[QHBoxLayout, list]:
    """Waagerechte Zeile aus Knöpfen; ein Klick ruft die zugehörige Methode auf."""
    zeile, liste = QHBoxLayout(), []
    for text, aktion in knoepfe:
        knopf = QPushButton(text)
        knopf.clicked.connect(aktion)
        zeile.addWidget(knopf)
        liste.append(knopf)
    return zeile, liste


# ---------------------------------------------------------------------------
# Hauptfenster
# ---------------------------------------------------------------------------

class Hauptfenster(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{kern.WERKZEUG} {kern.VERSION}")
        self.resize(1100, 720)
        self.letzter_ordner: Path | None = None
        # Thread und Arbeiter als Attribute halten, sonst entsorgt sie Python,
        # während der Thread noch läuft.
        self._thread: QThread | None = None
        self._arbeiter: Arbeiter | None = None

        self.reiter = QTabWidget()
        self.reiter.addTab(self._reiter_merkmale(), "Merkmale aus Text")
        self.reiter.addTab(self._reiter_zeit(), "Zeitstempel umrechnen")
        self.reiter.addTab(self._reiter_verlauf(), "Browserverlauf")

        self.protokoll = QPlainTextEdit(readOnly=True)
        self.protokoll.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.protokoll.setMaximumBlockCount(5000)   # vollständig ist die Logdatei
        teiler = QSplitter(Qt.Vertical)
        teiler.addWidget(self.reiter)
        teiler.addWidget(self.protokoll)
        teiler.setSizes([540, 160])
        self.setCentralWidget(teiler)

        self.fortschritt = QProgressBar(maximumWidth=180, visible=False)
        self.fortschritt.setRange(0, 0)  # 0..0 = „läuft“ ohne Prozentwert
        knopf_ablage = QPushButton("Ablage öffnen")
        knopf_ablage.clicked.connect(self._ablage_oeffnen)
        self.statusBar().showMessage(f"Ablage: {kern.ablage_wurzel()}")
        self.statusBar().addPermanentWidget(knopf_ablage)
        self.statusBar().addPermanentWidget(self.fortschritt)

        # Protokoll zuletzt einrichten: Erst jetzt gibt es das Textfeld.
        self.qt_protokoll = QtProtokoll()
        self.qt_protokoll.sender.zeile.connect(self._protokollzeile)
        self.logdatei = kern.protokoll_einrichten(self.qt_protokoll)
        kern.kopf_protokollieren()
        log.info("Protokolldatei %s", self.logdatei)

    # ----- Protokoll, Fehler, Ablage (laufen immer im GUI-Thread) -----
    @Slot(int, str)
    def _protokollzeile(self, stufe: int, zeile: str) -> None:
        if stufe >= logging.WARNING:
            farbe = "#c00000" if stufe >= logging.ERROR else "#b35c00"
            # appendHtml wertet Tags aus, spitze Klammern aus Daten daher maskieren
            zeile = zeile.replace("&", "&amp;").replace("<", "&lt;")
            self.protokoll.appendHtml(f'<span style="color:{farbe}">{zeile}</span>')
        else:
            self.protokoll.appendPlainText(zeile)

    @Slot(str, str)
    def _fehler(self, text: str, details: str) -> None:
        box = QMessageBox(QMessageBox.Critical, "Fehler", text, parent=self)
        box.setDetailedText(details)     # Traceback hinter „Details“
        box.exec()

    @Slot()
    def _ablage_oeffnen(self) -> None:
        ordner_oeffnen(self.letzter_ordner or kern.ablage_wurzel())

    def _gesichert(self, ordner: Path) -> None:
        self.letzter_ordner = ordner
        QMessageBox.information(self, "Gesichert",
                                f"Abgelegt mit Prüfsummen in\n{ordner}")

    # ----- Hintergrund -----
    def _im_hintergrund(self, aufgabe, *args, fertig) -> None:
        """Aufgabe in einem neuen QThread starten; ``fertig`` erhält das Ergebnis.

        ``fertig`` muss eine Methode dieses Fensters sein. Nur dann weiß Qt, dass
        der Aufruf in den GUI-Thread gehört. Ein Lambda liefe im Arbeiter-Thread.
        """
        if self._thread is not None:     # ein Lauf zur Zeit
            return
        self._thread, self._arbeiter = QThread(self), Arbeiter(aufgabe, *args)
        self._arbeiter.moveToThread(self._thread)
        self._thread.started.connect(self._arbeiter.ausfuehren)
        self._arbeiter.fertig.connect(fertig)
        self._arbeiter.fehler.connect(self._fehler)
        self._arbeiter.fertig.connect(self._thread.quit)
        self._arbeiter.fehler.connect(self._thread.quit)
        self._thread.finished.connect(self._aufraeumen)
        self._beschaeftigt(True)
        self._thread.start()

    @Slot()
    def _aufraeumen(self) -> None:
        self._arbeiter.deleteLater()     # freigeben, wenn nichts mehr unterwegs ist
        self._thread.deleteLater()
        self._thread = self._arbeiter = None
        self._beschaeftigt(False)

    @property
    def beschaeftigt(self) -> bool:
        return self._thread is not None

    def _beschaeftigt(self, an: bool) -> None:
        self.knopf_verlauf.setEnabled(not an)
        self.fortschritt.setVisible(an)
        if an:
            QGuiApplication.setOverrideCursor(Qt.BusyCursor)
        else:
            QGuiApplication.restoreOverrideCursor()

    # ----- Reiter 1: Merkmale aus Text (werkstatt.muster) -----
    def _reiter_merkmale(self) -> QWidget:
        seite, layout = QWidget(), QVBoxLayout()
        seite.setLayout(layout)
        knoepfe, _ = knopfzeile(("Textdatei laden …", self._text_laden),
                                ("Merkmale suchen", self._merkmale_suchen),
                                ("Ergebnis sichern", self._merkmale_sichern))
        knoepfe.addStretch()
        self.merkmale_info = QLabel()
        knoepfe.addWidget(self.merkmale_info)
        layout.addLayout(knoepfe)
        self.eingabe = QPlainTextEdit(
            placeholderText="Text hier einfügen oder eine Textdatei laden")
        layout.addWidget(self.eingabe, 1)
        self.merkmale_modell = ZeilenModell(["art", "wert", "gueltig", "roh"],
                                            rot_wenn=lambda z: not z["gueltig"])
        layout.addWidget(tabellenansicht(self.merkmale_modell), 2)
        self.merkmale: list[dict] = []
        return seite

    @Slot()
    def _text_laden(self) -> None:
        pfad, _ = QFileDialog.getOpenFileName(
            self, "Textdatei", "", "Text (*.txt *.csv *.json *.html);;Alle (*)")
        if pfad:
            # errors="replace": kaputte Kodierung bleibt lesbar; den Beleg für das
            # Original liefert der Hash im Protokoll.
            text = Path(pfad).read_text(encoding="utf-8", errors="replace")
            self.eingabe.setPlainText(text)
            log.info("Text geladen: %s  SHA-256 %s", pfad, kern.sha256(pfad))

    @Slot()
    def _merkmale_suchen(self) -> None:
        text = self.eingabe.toPlainText()  # Regex dauert Millisekunden: kein Thread
        self.merkmale = kern.merkmale_suchen(text)
        self.merkmale_modell.setzen(self.merkmale)
        self.merkmale_info.setText(f"{len(self.merkmale)} Merkmale")
        log.info("%d Merkmale in %d Zeichen", len(self.merkmale), len(text))

    @Slot()
    def _merkmale_sichern(self) -> None:
        if not self.merkmale:
            QMessageBox.information(self, "Sichern", "Erst Merkmale suchen.")
            return
        self._gesichert(kern.vorgang_sichern(
            "merkmale", self.eingabe.toPlainText(), self.merkmale))

    # ----- Reiter 2: Zeitstempel umrechnen (werkstatt.zeit) -----
    def _reiter_zeit(self) -> QWidget:
        seite, layout = QWidget(), QVBoxLayout()
        seite.setLayout(layout)
        oben = QHBoxLayout()
        self.zeit_format = QComboBox()
        self.zeit_format.addItems(list(kern.FORMATE))
        oben.addWidget(QLabel("Format:"))
        oben.addWidget(self.zeit_format)
        knoepfe, _ = knopfzeile(("Umrechnen", self._zeiten_umrechnen),
                                ("Ergebnis sichern", self._zeiten_sichern))
        oben.addLayout(knoepfe)
        oben.addStretch()
        self.zeit_info = QLabel("Ortszeit: Europe/Berlin")
        oben.addWidget(self.zeit_info)
        layout.addLayout(oben)
        self.zeit_eingabe = QPlainTextEdit(
            placeholderText="Ein Zeitstempel je Zeile, z. B. 1774747800")
        layout.addWidget(self.zeit_eingabe, 1)
        self.zeit_modell = ZeilenModell(
            ["eingabe", "format", "utc", "ortszeit", "hinweis"],
            rot_wenn=lambda z: not z["ok"])
        layout.addWidget(tabellenansicht(self.zeit_modell), 2)
        self.zeiten: list[dict] = []
        return seite

    @Slot()
    def _zeiten_umrechnen(self) -> None:
        self.zeiten = kern.zeiten_umrechnen(self.zeit_eingabe.toPlainText(),
                                            self.zeit_format.currentText())
        self.zeit_modell.setzen(self.zeiten)
        fehlerhaft = sum(not z["ok"] for z in self.zeiten)
        self.zeit_info.setText(
            f"{len(self.zeiten)} Werte, {fehlerhaft} nicht umrechenbar")

    @Slot()
    def _zeiten_sichern(self) -> None:
        if not self.zeiten:
            QMessageBox.information(self, "Sichern", "Erst umrechnen.")
            return
        self._gesichert(kern.vorgang_sichern(
            "zeit", self.zeit_eingabe.toPlainText(), self.zeiten))

    # ----- Reiter 3: Browserverlauf (werkstatt.verlauf, werkstatt.zeit) -----
    def _reiter_verlauf(self) -> QWidget:
        seite, layout = QWidget(), QVBoxLayout()
        seite.setLayout(layout)
        zeile = QHBoxLayout()
        self.verlauf_pfad = QLineEdit(placeholderText="Pfad zur Datei History")
        zeile.addWidget(QLabel("History-Datei:"))
        zeile.addWidget(self.verlauf_pfad, 1)
        knoepfe, _ = knopfzeile(("Durchsuchen …", self._verlauf_waehlen),
                                ("Beispieldatei", self._verlauf_beispiel))
        zeile.addLayout(knoepfe)
        layout.addLayout(zeile)
        zeile2 = QHBoxLayout()
        self.verlauf_filter = QLineEdit(maximumWidth=260,
                                        placeholderText="z. B. forum")
        self.knopf_verlauf = QPushButton("Auswerten und als CSV sichern")
        self.knopf_verlauf.clicked.connect(self._verlauf_auswerten)
        self.verlauf_info = QLabel("Die Quelle wird nur als Kopie geöffnet.")
        zeile2.addWidget(QLabel("URL enthält:"))
        zeile2.addWidget(self.verlauf_filter)
        zeile2.addWidget(self.knopf_verlauf)
        zeile2.addStretch()
        zeile2.addWidget(self.verlauf_info)
        layout.addLayout(zeile2)
        self.verlauf_modell = ZeilenModell(
            ["zeit_berlin", "url", "titel", "dauer_s"])
        layout.addWidget(tabellenansicht(self.verlauf_modell), 1)
        return seite

    @Slot()
    def _verlauf_waehlen(self) -> None:
        pfad, _ = QFileDialog.getOpenFileName(self, "Chromium-History wählen")
        if pfad:
            self.verlauf_pfad.setText(pfad)

    @Slot()
    def _verlauf_beispiel(self) -> None:
        ziel = kern.ablage_wurzel() / "beispiele" / "History"
        pfad = verlauf.beispiel_verlauf_erzeugen(ziel)
        self.verlauf_pfad.setText(str(pfad))
        log.info("Fiktive Beispieldatei erzeugt: %s", pfad)

    @Slot()
    def _verlauf_auswerten(self) -> None:
        # Im Thread: Kopieren und Hashen großer Dateien kann Sekunden dauern.
        self._im_hintergrund(kern.verlauf_auswerten,
                             self.verlauf_pfad.text().strip(),
                             self.verlauf_filter.text().strip(),
                             fertig=self._verlauf_fertig)

    @Slot(object)
    def _verlauf_fertig(self, ergebnis) -> None:
        zeilen, anzahl, self.letzter_ordner = ergebnis
        self.verlauf_modell.setzen(zeilen)
        self.verlauf_info.setText(f"{len(zeilen)} von {anzahl.get('visits')} "
                                  f"Besuchen · {self.letzter_ordner.name}")

    def closeEvent(self, ereignis) -> None:                   # noqa: N802
        # Beenden während eines Laufs würde halbe Dateien hinterlassen.
        if self.beschaeftigt and QMessageBox.question(
                self, "Beenden", "Ein Lauf ist noch aktiv. Trotzdem beenden?"
        ) != QMessageBox.Yes:
            ereignis.ignore()
            return
        ereignis.accept()


def ausnahmen_als_dialog() -> None:
    """Unerwartete Fehler in Slots als Dialog und ins Protokoll, nicht nur stderr.

    Ein Programm, das aus dem Startmenü kommt, hat kein sichtbares stderr. Ohne
    diesen Haken bliebe ein Fehler für den Sachbearbeiter unsichtbar.
    """
    def haken(typ, wert, tb):
        log.error("Unerwarteter Fehler: %s", wert, exc_info=(typ, wert, tb))
        QMessageBox.critical(None, "Fehler", f"{typ.__name__}: {wert}")
    sys.excepthook = haken


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv or sys.argv)
    app.setApplicationName("OSINT-Werkstatt")
    # Unter Wayland ordnet die Shell das Fenster über diesen Namen der Datei
    # osint-werkstatt.desktop zu (Symbol und Name im Dock).
    app.setDesktopFileName("osint-werkstatt")
    ausnahmen_als_dialog()
    fenster = Hauptfenster()
    fenster.show()
    return app.exec()


def qt_selbsttest() -> int:
    """Fenster offscreen aufbauen und wieder schließen.

    Prüft in der gebauten Fassung, ob die Qt-Plattform-Plugins im Paket sind. Das
    ist der häufigste Fehler bei PyInstaller und Qt.
    """
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication(sys.argv[:1])
    fenster = Hauptfenster()
    fenster.show()
    app.processEvents()
    ok = fenster.reiter.count() == 3
    print(f"{'OK  ' if ok else 'FEHL'} Qt-Fenster (Plattform {app.platformName()})")
    fenster.close()
    return 0 if ok else 1
