"""Fiktive Übungsdaten für das Forum „Stadtgespräch Musterstadt“.

Der Übungsserver (``werkstatt.testserver``) liefert diese Daten als JSON-API und als
HTML-Seiten aus. Alles ist erfunden und wird bei jedem Start gleich erzeugt
(fester Startwert für den Zufallsgenerator) – so passen Handbuch, Tests und Übungen
immer zusammen. → Handbuch 3.1 „Der Übungsserver“

Das Fallbeispiel: In einem Stadtteilforum tauchen Spendenaufrufe für ein angebliches
Tierheim und eine angebliche Flutopferhilfe auf. Die Beiträge enthalten Kontaktdaten
in uneinheitlicher Schreibweise – genau das, was wir an Tag 1 abholen und auslesen
und an Tag 2 auswerten.

- E-Mail-Adressen nur unter example.org / example.com / example.net (RFC 2606)
- IBANs mit gültiger Prüfziffer, aber erfundenen Bankleitzahlen (00010000 …)
- Rufnummern frei erfunden
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone

STARTWERT = 2026  # fester Startwert → jedes Mal dieselben Daten


@dataclass(frozen=True)
class Thema:
    id: int
    titel: str


@dataclass(frozen=True)
class Mitglied:
    name: str          # Pseudonym im Forum, z. B. "sonnenblume_77"
    seit: str          # Datum der Anmeldung (ISO 8601)
    beitraege: int     # Anzahl Beiträge
    ort: str           # selbst angegebener Ort (frei erfunden)


@dataclass(frozen=True)
class Beitrag:
    id: int
    thema_id: int
    autor: str
    zeit_ms: int       # Unix-Zeit in Millisekunden (UTC), wie viele Web-APIs sie liefern
    text: str
    antworten: int

    def als_dict(self) -> dict:
        return asdict(self)


THEMEN = [
    Thema(1, "Neues aus dem Viertel"),
    Thema(2, "Tierheim Pfotenglück braucht Hilfe"),
    Thema(3, "Flohmarkt und Tauschbörse"),
    Thema(4, "Hochwasser – Hilfe für Betroffene"),
    Thema(5, "Verkehr und Baustellen"),
]

PSEUDONYME = [
    "sonnenblume_77", "kiezkater", "radler_nord", "oma_hilde", "baustellenfan",
    "pfotenfreund", "helferherz24", "flohmarktqueen", "nachtschicht", "lindenblatt",
    "spendensammler_mz", "tierretter_ost", "elbufer", "musterstadt_info", "kaffeetante",
]

ORTE = ["Musterstadt-Nord", "Musterstadt-Süd", "Altstadt", "Am Hafen", "Lindenviertel", "–"]

# Fiktive Bankleitzahlen: beginnen mit 000 und sind keiner Bank zugeordnet.
_FIKTIVE_BLZ = ["00010000", "00020000", "00030000"]

ALLTAG = [
    "Weiß jemand, warum die Linie 4 heute ausfällt?",
    "Am Samstag ist wieder Wochenmarkt auf dem Lindenplatz.",
    "Die Baustelle an der Hafenstraße dauert laut Aushang bis Ende April.",
    "Verschenke einen gut erhaltenen Kinderwagen, bitte per PN melden.",
    "Hat noch jemand den Stromausfall gestern Abend bemerkt?",
    "Suche Mitfahrgelegenheit zum Bahnhof, Montag früh.",
    "Danke an alle, die beim Frühjahrsputz im Park geholfen haben!",
    "Der Bäcker an der Ecke hat jetzt sonntags geöffnet.",
]


def iban_pruefziffer(blz: str, konto: str) -> str:
    """Berechnet die zweistellige IBAN-Prüfziffer (Modulo 97) für eine deutsche IBAN.

    → Handbuch 7.7 „Praxis: E-Mail, Telefon, IBAN, Handles“
    """
    bban = blz + konto
    # Länderkennung DE → 13 14, dazu "00" als Platzhalter für die Prüfziffer
    zahl = int(bban + "131400")
    return f"{98 - zahl % 97:02d}"


def erzeuge_iban(zufall: random.Random) -> str:
    blz = zufall.choice(_FIKTIVE_BLZ)
    konto = f"{zufall.randrange(10**9, 10**10)}"
    return f"DE{iban_pruefziffer(blz, konto)}{blz}{konto}"


def iban_mit_leerzeichen(iban: str) -> str:
    """DE89 0001 0000 … – so stehen IBANs oft in Texten."""
    return " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))


def _rufnummer(zufall: random.Random) -> tuple[str, str]:
    """Liefert eine fiktive Rufnummer national und international geschrieben."""
    vorwahl = zufall.choice(["030", "040", "0221", "089", "0151", "0170"])
    teilnehmer = f"{zufall.randrange(1000000, 9999999)}"
    national = zufall.choice([
        f"{vorwahl} {teilnehmer}",
        f"{vorwahl}/{teilnehmer}",
        f"{vorwahl}-{teilnehmer[:3]} {teilnehmer[3:]}",
    ])
    international = zufall.choice([
        f"+49 {vorwahl[1:]} {teilnehmer}",
        f"+49 ({vorwahl[1:]}) {teilnehmer}",
        f"0049 {vorwahl[1:]} {teilnehmer}",
    ])
    return national, international


def _spendenaufruf(zufall: random.Random, autor: str, konten: list[str]) -> str:
    iban = zufall.choice(konten)
    national, international = _rufnummer(zufall)
    mail = zufall.choice([
        f"{autor.replace('_', '.')}@example.org",
        f"hilfe-{zufall.randrange(10, 99)}@example.com",
        f"spenden.musterstadt@example.net",
    ])
    schreibweise = zufall.choice([iban, iban_mit_leerzeichen(iban), iban.lower()])
    vorlagen = [
        f"Bitte helft! Jeder Euro zählt. Spenden an {schreibweise}, Fragen an {mail}.",
        f"Wir sammeln weiter. Konto: {schreibweise} – Rückruf unter {national}.",
        f"Dringend: Futter wird knapp. IBAN {schreibweise}. Infos auch bei @{zufall.choice(PSEUDONYME)}.",
        f"Wer nicht überweisen kann: Ruft an unter {international} oder schreibt an {mail}.",
        f"Update: Bisher 1.240 € gesammelt! Weiter geht's: {schreibweise}",
    ]
    return zufall.choice(vorlagen)


def erzeuge_daten() -> tuple[list[Thema], list[Mitglied], list[Beitrag]]:
    """Erzeugt Themen, Mitglieder und 120 Beiträge – immer dieselben."""
    zufall = random.Random(STARTWERT)
    konten = [erzeuge_iban(zufall) for _ in range(4)]
    # eine absichtlich falsche IBAN (Prüfziffer verdreht) für die Prüfübung in Kapitel 7
    falsch = konten[0][:2] + konten[0][3] + konten[0][2] + konten[0][4:]
    konten_mit_fehler = konten + [falsch]

    mitglieder = []
    for name in PSEUDONYME:
        seit = datetime(2023, 1, 1) + timedelta(days=zufall.randrange(0, 1000))
        mitglieder.append(Mitglied(name, seit.date().isoformat(), 0, zufall.choice(ORTE)))

    beitraege: list[Beitrag] = []
    # Zeitraum: 20.03.2026 bis 05.04.2026 – darin liegt die Umstellung auf Sommerzeit (29.03.)
    beginn = datetime(2026, 3, 20, 6, 0, tzinfo=timezone.utc)
    for nummer in range(1, 121):
        thema = zufall.choice(THEMEN)
        if thema.id in (2, 4):
            autor = zufall.choice(["spendensammler_mz", "tierretter_ost", "helferherz24", "pfotenfreund"])
            text = _spendenaufruf(zufall, autor, konten_mit_fehler)
        else:
            autor = zufall.choice(PSEUDONYME)
            text = zufall.choice(ALLTAG)
        zeitpunkt = beginn + timedelta(minutes=zufall.randrange(0, 16 * 24 * 60))
        beitraege.append(Beitrag(
            id=nummer,
            thema_id=thema.id,
            autor=autor,
            zeit_ms=int(zeitpunkt.timestamp() * 1000),
            text=text,
            antworten=zufall.randrange(0, 15),
        ))

    beitraege.sort(key=lambda b: b.zeit_ms)
    # IDs nach Zeit neu vergeben, damit „neuere Beiträge = höhere ID“ gilt
    beitraege = [Beitrag(i, b.thema_id, b.autor, b.zeit_ms, b.text, b.antworten)
                 for i, b in enumerate(beitraege, start=1)]

    zaehler: dict[str, int] = {}
    for b in beitraege:
        zaehler[b.autor] = zaehler.get(b.autor, 0) + 1
    mitglieder = [Mitglied(m.name, m.seit, zaehler.get(m.name, 0), m.ort) for m in mitglieder]
    return THEMEN, mitglieder, beitraege
