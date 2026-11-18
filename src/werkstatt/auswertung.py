"""Datenauswertung mit pandas: einlesen, bereinigen, zusammenführen, gruppieren, ausgeben.

Übungsdaten (alle fiktiv):

- ``hinweise.csv``    – Hinweise aus der Bevölkerung zu den Spendenaufrufen,
                        Semikolon, Zeichensatz Windows-1252, uneinheitlich erfasst
- ``bankauskunft.xlsx`` – Auskunft zu Konten (fiktive Bank „Musterbank“)

    python -m werkstatt.auswertung daten/      # Beispieldateien erzeugen
"""

from __future__ import annotations

import random
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd

from werkstatt.daten import STARTWERT, erzeuge_iban, iban_mit_leerzeichen
from werkstatt.muster import iban_gueltig, iban_normalisieren

# ---------------------------------------------------------------------------
# Beispieldateien → Handbuch 11.2
# ---------------------------------------------------------------------------


def beispieldateien_erzeugen(ordner: str | Path) -> tuple[Path, Path]:
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    zufall = random.Random(STARTWERT)
    konten = [erzeuge_iban(zufall) for _ in range(4)]   # dieselben Konten wie im Forum

    kanaele = ["Telefon", "telefon", "E-Mail", "e-mail ", "Online", " Online", "Brief"]
    datumsformen = ["%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"]
    zeilen = []
    for nummer in range(1, 41):
        konto = zufall.choice(konten)
        schreibweise = zufall.choice([konto, iban_mit_leerzeichen(konto), konto.lower()])
        tag = pd.Timestamp("2026-03-20") + pd.Timedelta(days=zufall.randrange(0, 17))
        betrag = zufall.choice([10, 20, 25, 50, 100, 150])
        zeilen.append({
            "Nr": nummer,
            "Eingang": tag.strftime(zufall.choice(datumsformen)),
            "Kanal": zufall.choice(kanaele),
            "IBAN": schreibweise if nummer % 13 else "",          # einige fehlen
            "Betrag": f"{betrag},00 €" if nummer % 2 else f"{betrag} EUR",
            "Bemerkung": zufall.choice(["", "Spende überwiesen", "Aufruf im Forum gesehen",
                                        "Anruf erhalten", "Überweisung zurückgeholt"]),
        })
    # zwei echte Doppelerfassungen
    zeilen.append(dict(zeilen[3]))
    zeilen.append(dict(zeilen[17]))
    hinweise = ordner / "hinweise.csv"
    pd.DataFrame(zeilen).to_csv(hinweise, sep=";", index=False, encoding="cp1252")

    bank = pd.DataFrame({
        "IBAN": [iban_mit_leerzeichen(k) for k in konten[:3]],   # das vierte Konto fehlt in der Auskunft
        "Bank": ["Musterbank Nord", "Musterbank Süd", "Musterbank Nord"],
        "Kontoart": ["Girokonto", "Tagesgeld", "Girokonto"],
        "Eröffnet": pd.to_datetime(["2026-02-27", "2026-03-02", "2026-03-15"]),
    })
    bankauskunft = ordner / "bankauskunft.xlsx"
    bank.to_excel(bankauskunft, index=False, sheet_name="Auskunft")
    return hinweise, bankauskunft


# ---------------------------------------------------------------------------
# Einlesen → Handbuch 11.2 „CSV und Excel einlesen“
# ---------------------------------------------------------------------------

def hinweise_einlesen(pfad: str | Path) -> pd.DataFrame:
    """Alles erst als Text einlesen (``dtype=str``) – sonst rät pandas Typen und
    macht z. B. aus führenden Nullen Zahlen. Umwandeln kommt beim Bereinigen."""
    return pd.read_csv(pfad, sep=";", encoding="cp1252", dtype=str, keep_default_na=False)


def bankauskunft_einlesen(pfad: str | Path) -> pd.DataFrame:
    return pd.read_excel(pfad, sheet_name="Auskunft", dtype={"IBAN": str})


# ---------------------------------------------------------------------------
# Bereinigen → Handbuch 11.3
# ---------------------------------------------------------------------------

KANAELE = {"telefon": "Telefon", "e-mail": "E-Mail", "online": "Online", "brief": "Brief"}


def betrag_als_zahl(text: str) -> float | None:
    """"50,00 €" / "50 EUR" → 50.0"""
    sauber = text.replace("€", "").replace("EUR", "").replace(".", "").replace(",", ".").strip()
    return float(sauber) if sauber else None


DATUMSFORMATE = ["%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"]


def datum_einlesen(texte: pd.Series) -> pd.Series:
    """Mehrere bekannte Datumsformate nacheinander probieren.

    Falle: ``pd.to_datetime(…, format="mixed", dayfirst=True)`` liest "2026-04-05"
    als 4. Mai! Mit festen Formaten passiert das nicht; was in keines passt, wird NaT.
    → Handbuch 11.3
    """
    ergebnis = pd.Series(pd.NaT, index=texte.index, dtype="datetime64[ns]")
    for format_ in DATUMSFORMATE:
        offen = ergebnis.isna()
        ergebnis[offen] = pd.to_datetime(texte[offen], format=format_, errors="coerce")
    return ergebnis


def hinweise_bereinigen(roh: pd.DataFrame) -> pd.DataFrame:
    df = roh.copy()
    df.columns = [s.strip().lower() for s in df.columns]               # einheitliche Spaltennamen
    # " Online", "e-mail " … → eine Schreibweise je Kanal
    df["kanal"] = df["kanal"].str.strip().str.lower().map(KANAELE)
    df["iban"] = df["iban"].map(iban_normalisieren).replace("", pd.NA)  # leer → fehlender Wert
    df["iban_gueltig"] = df["iban"].map(lambda i: iban_gueltig(i) if isinstance(i, str) else False)
    df["betrag"] = df["betrag"].map(betrag_als_zahl)
    df["eingang"] = datum_einlesen(df["eingang"])
    df["nr"] = df["nr"].astype(int)
    df = df.drop_duplicates()                                            # Doppelerfassungen raus
    return df.sort_values("eingang").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Zusammenführen und filtern → Handbuch 11.4
# ---------------------------------------------------------------------------

def mit_bankauskunft(hinweise: pd.DataFrame, bank: pd.DataFrame) -> pd.DataFrame:
    """Linker Join: alle Hinweise behalten, Bankdaten dazu, wo vorhanden.

    ``indicator=True`` ergänzt die Spalte ``_merge`` (both / left_only) – so sieht man
    sofort, zu welchen Konten noch keine Auskunft vorliegt.
    """
    bank = bank.rename(columns=str.lower).rename(columns={"eröffnet": "eroeffnet"})
    bank["iban"] = bank["iban"].map(iban_normalisieren)
    return hinweise.merge(bank, on="iban", how="left", indicator=True)


def ohne_auskunft(zusammen: pd.DataFrame) -> pd.DataFrame:
    """Boolesche Maske: nur Zeilen mit IBAN, aber ohne Bankdaten."""
    maske = (zusammen["_merge"] == "left_only") & zusammen["iban"].notna()
    return zusammen.loc[maske, ["nr", "eingang", "iban", "betrag"]]


# ---------------------------------------------------------------------------
# Gruppieren, zählen, ausgeben → Handbuch 11.5
# ---------------------------------------------------------------------------

def je_konto(zusammen: pd.DataFrame) -> pd.DataFrame:
    return (zusammen.dropna(subset=["iban"])
            .groupby("iban", as_index=False)
            .agg(hinweise=("nr", "count"), summe=("betrag", "sum"),
                 erster=("eingang", "min"), letzter=("eingang", "max"),
                 bank=("bank", "first"))
            .sort_values(["hinweise", "iban"], ascending=[False, True]))


def je_tag_und_kanal(df: pd.DataFrame) -> pd.DataFrame:
    """Kreuztabelle: Tage in den Zeilen, Kanäle in den Spalten."""
    return pd.crosstab(df["eingang"].dt.date, df["kanal"])


def bericht_schreiben(blaetter: dict[str, pd.DataFrame], pfad: str | Path) -> Path:
    """Mehrere Tabellen in eine Excel-Datei, je Tabelle ein Blatt."""
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(pfad, engine="openpyxl") as schreiber:
        for name, tabelle in blaetter.items():
            tabelle.to_excel(schreiber, sheet_name=name[:31], index=not isinstance(
                tabelle.index, pd.RangeIndex))
    return pfad


# ---------------------------------------------------------------------------
# Brücke zu SQLite → Handbuch 11.6
# ---------------------------------------------------------------------------

def aus_sqlite(pfad: str | Path, sql: str, parameter: tuple | dict = ()) -> pd.DataFrame:
    """Abfrageergebnis direkt als DataFrame (schreibgeschützt geöffnet)."""
    uri = f"{Path(pfad).resolve().as_uri()}?mode=ro"
    # Achtung: "with sqlite3.connect(...)" schließt die Verbindung NICHT (nur commit/rollback),
    # deshalb closing() → Handbuch 9.4
    with closing(sqlite3.connect(uri, uri=True)) as verbindung:
        return pd.read_sql_query(sql, verbindung, params=parameter)


if __name__ == "__main__":
    for datei in beispieldateien_erzeugen(sys.argv[1] if len(sys.argv) > 1 else "daten"):
        print("Erzeugt:", datei)
