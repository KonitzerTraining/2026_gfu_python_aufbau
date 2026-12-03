"""Vorführung: Dateien hashen und Integrität prüfen (nur Standardbibliothek).

Läuft überall, auch ohne Kursprojekt:  python beispiele/demo_hashen.py
Legt alle Dateien in einem temporären Ordner an und räumt danach auf.
"""
import hashlib
import tempfile
from pathlib import Path

# --- Teil 1: Ein Hash ist ein Fingerabdruck ----------------------------------
print("== Teil 1: Gleiche Eingabe, gleicher Hash – kleine Änderung, ganz anderer Hash")
for text in ["Spendenaufruf Tierheim", "Spendenaufruf Tierheim.", "Spendenaufruf Tierheim"]:
    print(f"  {text!r:28} → {hashlib.sha256(text.encode('utf-8')).hexdigest()[:32]}…")
# hashlib arbeitet mit Bytes, deshalb .encode(). hexdigest() gibt 64 Hex-Zeichen (256 Bit).


# --- Teil 2: Dateien blockweise hashen ----------------------------------------
def datei_hash(pfad: Path, blockgroesse: int = 1024 * 1024) -> str:
    """SHA-256 einer Datei. Liest in Blöcken, damit auch große Dateien kaum Speicher brauchen."""
    h = hashlib.sha256()
    with pfad.open("rb") as f:                      # "rb": Bytes, keine Textumwandlung
        while block := f.read(blockgroesse):
            h.update(block)                         # Hash Stück für Stück fortschreiben
    return h.hexdigest()


ordner = Path(tempfile.mkdtemp(prefix="beweise_"))
(ordner / "beitrag_017.html").write_text("<p>Bitte spendet an DE89 3704 0044 0532 0130 00</p>\n",
                                         encoding="utf-8")
(ordner / "screenshot.png").write_bytes(bytes(range(256)) * 400)   # Platzhalter, 100 KB
(ordner / "notiz.txt").write_text("Gesichert am 03.12.2026, 14:05 UTC\n", encoding="utf-8")

print("\n== Teil 2: Dateien hashen")
for datei in sorted(ordner.iterdir()):
    print(f"  {datei_hash(datei)}  {datei.name}")

# Ab Python 3.11 geht es auch kürzer; das Ergebnis ist identisch:
with (ordner / "notiz.txt").open("rb") as f:
    kurz = hashlib.file_digest(f, "sha256").hexdigest()
print(f"  file_digest stimmt überein: {kurz == datei_hash(ordner / 'notiz.txt')}")


# --- Teil 3: SHA256SUMS schreiben – dasselbe Format wie das Werkzeug sha256sum ---
print("\n== Teil 3: Prüfsummendatei schreiben")
summen = ordner / "SHA256SUMS"
zeilen = [f"{datei_hash(d)}  {d.name}" for d in sorted(ordner.iterdir()) if d != summen]
summen.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
print(summen.read_text(encoding="utf-8"), end="")
print("  (im selben Ordner auch ohne Python prüfbar: Linux sha256sum -c SHA256SUMS,")
print("   macOS shasum -a 256 -c SHA256SUMS)")


# --- Teil 4: Prüfen – und eine Manipulation entdecken -------------------------
def pruefen(summendatei: Path) -> bool:
    """Liest SHA256SUMS und vergleicht jede Datei mit ihrem gespeicherten Hash."""
    alles_ok = True
    for zeile in summendatei.read_text(encoding="utf-8").splitlines():
        erwartet, name = zeile.split("  ", 1)       # zwei Leerzeichen trennen Hash und Name
        datei = summendatei.parent / name
        if not datei.exists():
            print(f"  FEHLT    {name}")
            alles_ok = False
        elif datei_hash(datei) != erwartet:
            print(f"  GEÄNDERT {name}")
            alles_ok = False
        else:
            print(f"  OK       {name}")
    return alles_ok


print("\n== Teil 4a: Prüfen direkt nach dem Sichern")
print("  Ergebnis:", pruefen(summen))

print("\n== Teil 4b: Jemand ändert eine einzige Ziffer der IBAN …")
html = ordner / "beitrag_017.html"
html.write_text(html.read_text(encoding="utf-8").replace("0130", "0131"), encoding="utf-8")
print("  Ergebnis:", pruefen(summen))

# --- Aufräumen -----------------------------------------------------------------
for d in ordner.iterdir():
    d.unlink()
ordner.rmdir()
print("\nMerksatz: Hash direkt beim Sichern bilden und getrennt aufbewahren. Ein Hash beweist,")
print("dass sich eine Datei seitdem nicht verändert hat – nicht, dass ihr Inhalt wahr ist.")
