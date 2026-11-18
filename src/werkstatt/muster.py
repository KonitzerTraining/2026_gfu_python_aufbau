"""Reguläre Ausdrücke: Merkmale aus freiem Text ziehen.

E-Mail-Adressen, Telefonnummern, IBANs und Benutzernamen (@handle) stehen in
Forenbeiträgen in allen möglichen Schreibweisen. Die Muster hier sind bewusst mit
``re.VERBOSE`` geschrieben – mit Leerraum und Kommentaren, damit man sie in einem
halben Jahr noch versteht. → Handbuch 7.5 „Lesbare Muster mit re.VERBOSE“
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Die Muster
# ---------------------------------------------------------------------------

EMAIL = re.compile(r"""
    (?<![\w.+-])                 # Lookbehind: davor kein Zeichen, das zur Adresse gehören könnte
    (?P<lokal>[\w.+-]+)          # Teil vor dem @ (benannte Gruppe)
    @
    (?P<domain>[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,})   # Domain mit mindestens einer Endung
    \b
""", re.VERBOSE)

TELEFON = re.compile(r"""
    (?<![\w+])                   # nicht mitten in einer Zahl oder IBAN beginnen
    (?P<nummer>
        (?:\+|00)49[\s-]?(?:\(\d{2,5}\)|\d{2,5})   # international: +49 / 0049, Vorwahl ohne 0
      |
        0\d{2,5}                                    # national: Vorwahl mit führender 0
    )
    [\s/-]?
    (?P<teilnehmer>\d{3,4}[\s-]?\d{2,8})            # Teilnehmernummer, evtl. einmal getrennt
    (?!\d)                       # Lookahead: danach keine weitere Ziffer
""", re.VERBOSE)

IBAN = re.compile(r"""
    \b
    (?P<land>[A-Z]{2})           # Länderkennung, z. B. DE
    (?P<pruef>\d{2})             # zweistellige Prüfziffer
    (?P<rest>(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,3})?)   # BBAN, in Viererblöcken
    \b
""", re.VERBOSE | re.IGNORECASE)

HANDLE = re.compile(r"""
    (?<![\w@.])                  # nicht Teil einer E-Mail-Adresse (davor kein Buchstabe/Punkt)
    @(?P<name>[A-Za-z0-9_]{3,30})
    \b
    (?!\.[A-Za-z])               # danach keine Domain-Endung
""", re.VERBOSE)


# ---------------------------------------------------------------------------
# Normalisieren und prüfen
# ---------------------------------------------------------------------------

def iban_normalisieren(text: str) -> str:
    """Leerzeichen raus, Großbuchstaben: "de89 0001 …" → "DE890001…" """
    return re.sub(r"\s+", "", text).upper()


def iban_gueltig(iban: str) -> bool:
    """Prüfziffer nach ISO 13616 (Modulo 97) prüfen.

    Die ersten vier Zeichen ans Ende, Buchstaben in Zahlen (A=10 … Z=35),
    die ganze Zahl modulo 97 muss 1 ergeben. → Handbuch 7.7
    """
    iban = iban_normalisieren(iban)
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", iban):
        return False
    if iban.startswith("DE") and len(iban) != 22:
        return False
    umgestellt = iban[4:] + iban[:4]
    zahl = "".join(str(int(z, 36)) for z in umgestellt)   # int("A", 36) == 10
    return int(zahl) % 97 == 1


def telefon_normalisieren(treffer: re.Match) -> str:
    """Einheitliche Form +49… ohne Leer- und Trennzeichen."""
    nummer = re.sub(r"\D", "", treffer["nummer"])
    teilnehmer = re.sub(r"\D", "", treffer["teilnehmer"])
    if nummer.startswith("0049"):
        nummer = nummer[4:]
    elif nummer.startswith("49") and treffer["nummer"].lstrip().startswith("+"):
        nummer = nummer[2:]
    else:
        nummer = nummer[1:]          # nationale 0 weg
    return f"+49{nummer}{teilnehmer}"


# ---------------------------------------------------------------------------
# Alles zusammen
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Merkmal:
    art: str        # "email", "telefon", "iban", "handle"
    wert: str       # normalisierter Wert
    roh: str        # so stand es im Text
    gueltig: bool = True


def merkmale_finden(text: str) -> list[Merkmal]:
    """Alle Merkmale eines Textes, normalisiert. → Handbuch 7.6 „findall und finditer“

    ``finditer`` liefert Match-Objekte – mit Gruppen und Position. ``findall`` würde
    nur Strings (bzw. Tupel der Gruppen) liefern.
    """
    gefunden: list[Merkmal] = []
    for t in EMAIL.finditer(text):
        gefunden.append(Merkmal("email", t.group(0).lower(), t.group(0)))
    for t in IBAN.finditer(text):
        wert = iban_normalisieren(t.group(0))
        gefunden.append(Merkmal("iban", wert, t.group(0), iban_gueltig(wert)))
    # IBAN-Stellen merken, damit Ziffernblöcke darin nicht als Telefonnummer zählen
    iban_bereiche = [t.span() for t in IBAN.finditer(text)]
    for t in TELEFON.finditer(text):
        if any(a <= t.start() < e for a, e in iban_bereiche):
            continue
        gefunden.append(Merkmal("telefon", telefon_normalisieren(t), t.group(0).strip()))
    for t in HANDLE.finditer(text):
        gefunden.append(Merkmal("handle", t["name"].lower(), t.group(0)))
    return gefunden
