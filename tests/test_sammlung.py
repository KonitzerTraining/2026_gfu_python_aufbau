from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from werkstatt.abruf import Beitrag as ApiBeitrag
from werkstatt.muster import merkmale_finden
from werkstatt.sammlung import (
    Beitrag, Merkmal, autoren_zu_merkmal, beitrag_speichern, beitraege_mit,
    haeufigste_merkmale, notiz_setzen, quelle_holen, verbinden,
)

IBAN = "DE89370400440532013000"


def _beitrag(nummer, autor, text):
    return ApiBeitrag(nummer, 2, autor, datetime(2026, 3, 20 + nummer, tzinfo=timezone.utc), text)


def test_speichern_abfragen_aktualisieren():
    engine = verbinden("sqlite://")                    # Datenbank nur im Arbeitsspeicher
    with Session(engine) as s:
        quelle = quelle_holen(s, "Test", "http://test")
        for b in [_beitrag(1, "a", f"Konto {IBAN}"), _beitrag(2, "b", f"IBAN {IBAN} und a@example.org"),
                  _beitrag(3, "a", "nur Text")]:
            beitrag_speichern(s, quelle, b, merkmale_finden(b.text))
        # zweites Speichern derselben Beiträge erzeugt keine Doppelten
        beitrag_speichern(s, quelle, _beitrag(1, "a", f"Konto {IBAN}"), merkmale_finden(IBAN))
        s.commit()

        assert s.scalar(select(func.count()).select_from(Beitrag)) == 3
        assert s.scalar(select(func.count()).select_from(Merkmal)) == 2
        assert haeufigste_merkmale(s, "iban") == [(IBAN, 2)]
        assert [b.extern_id for b in beitraege_mit(s, IBAN)] == [1, 2]
        assert autoren_zu_merkmal(s, IBAN) == ["a", "b"]

        notiz_setzen(s, "iban", IBAN, "Auskunft angefragt")
        s.commit()
    with Session(engine) as s:
        assert s.scalar(select(Merkmal.notiz).where(Merkmal.wert == IBAN)) == "Auskunft angefragt"
        assert notiz_setzen(s, "iban", "gibtsnicht", "x") is None
    engine.dispose()
