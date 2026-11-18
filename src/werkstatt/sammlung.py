"""Eine eigene Datensammlung mit SQLAlchemy 2.

Im Grundlagenkurs hieß es noch ``Base = declarative_base()`` und
``Column(Integer, primary_key=True)``. SQLAlchemy 2 schreibt Modelle mit Typangaben
(``Mapped[int]``) – kürzer, und der Editor kennt die Typen. → Handbuch 10.1

Datenmodell::

    Quelle 1 ── n Beitrag n ── m Merkmal
                         (über die Tabelle fund, mit der Rohschreibweise)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Column, DateTime, ForeignKey, Integer, String, Table, Text, UniqueConstraint,
    create_engine, func, select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

from werkstatt.abruf import Beitrag as ApiBeitrag
from werkstatt.muster import Merkmal as GefundenesMerkmal


class Basis(DeclarativeBase):
    """Gemeinsame Basisklasse aller Modelle (früher: declarative_base())."""


# Verknüpfungstabelle für die n:m-Beziehung Beitrag ↔ Merkmal
fund = Table(
    "fund", Basis.metadata,
    Column("beitrag_id", ForeignKey("beitrag.id"), primary_key=True),
    Column("merkmal_id", ForeignKey("merkmal.id"), primary_key=True),
)


class Quelle(Basis):
    """Woher stammen die Daten? → Handbuch 10.2 „Tabellen als Modelle“"""

    __tablename__ = "quelle"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    url: Mapped[str] = mapped_column(String(500))

    beitraege: Mapped[list[Beitrag]] = relationship(back_populates="quelle")


class Beitrag(Basis):
    __tablename__ = "beitrag"
    __table_args__ = (UniqueConstraint("quelle_id", "extern_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    quelle_id: Mapped[int] = mapped_column(ForeignKey("quelle.id"))
    extern_id: Mapped[int]                     # ID in der Quelle (z. B. Beitrags-ID der API)
    autor: Mapped[str] = mapped_column(String(100), index=True)
    zeit: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    text: Mapped[str] = mapped_column(Text)

    quelle: Mapped[Quelle] = relationship(back_populates="beitraege")
    merkmale: Mapped[list[Merkmal]] = relationship(secondary=fund, back_populates="beitraege")

    def __repr__(self) -> str:
        return f"Beitrag({self.extern_id}, {self.autor!r}, {self.zeit:%d.%m.%Y})"


class Merkmal(Basis):
    __tablename__ = "merkmal"
    __table_args__ = (UniqueConstraint("art", "wert"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    art: Mapped[str] = mapped_column(String(20), index=True)      # email, telefon, iban, handle
    wert: Mapped[str] = mapped_column(String(200))
    gueltig: Mapped[bool] = mapped_column(default=True)
    notiz: Mapped[str | None] = mapped_column(Text)                # Optional → Spalte darf NULL sein

    beitraege: Mapped[list[Beitrag]] = relationship(secondary=fund, back_populates="merkmale")

    def __repr__(self) -> str:
        return f"Merkmal({self.art}={self.wert!r})"


# ---------------------------------------------------------------------------
# Verbindung → Handbuch 10.2 und 10.6
# ---------------------------------------------------------------------------

def verbinden(url: str = "sqlite:///sammlung.db", echo: bool = False) -> Engine:
    """Engine erzeugen und Tabellen anlegen (falls noch nicht vorhanden).

    Nur die URL entscheidet über die Datenbank, z. B.
    ``mysql+pymysql://nutzer:kennwort@host/db``, ``oracle+oracledb://…``,
    ``mssql+pyodbc://…?driver=ODBC+Driver+18+for+SQL+Server`` → Handbuch 10.6
    """
    engine = create_engine(url, echo=echo)
    Basis.metadata.create_all(engine)
    return engine


# ---------------------------------------------------------------------------
# Einfügen → Handbuch 10.3
# ---------------------------------------------------------------------------

def quelle_holen(sitzung: Session, name: str, url: str) -> Quelle:
    quelle = sitzung.scalar(select(Quelle).where(Quelle.name == name))
    if quelle is None:
        quelle = Quelle(name=name, url=url)
        sitzung.add(quelle)
    return quelle


def merkmal_holen(sitzung: Session, gefunden: GefundenesMerkmal) -> Merkmal:
    """Vorhandenes Merkmal wiederverwenden, sonst neu anlegen („get or create“)."""
    merkmal = sitzung.scalar(
        select(Merkmal).where(Merkmal.art == gefunden.art, Merkmal.wert == gefunden.wert))
    if merkmal is None:
        merkmal = Merkmal(art=gefunden.art, wert=gefunden.wert, gueltig=gefunden.gueltig)
        sitzung.add(merkmal)
        sitzung.flush()        # INSERT jetzt senden, damit die nächste Suche es findet
    return merkmal


def beitrag_speichern(sitzung: Session, quelle: Quelle, beitrag: ApiBeitrag,
                      merkmale: list[GefundenesMerkmal]) -> Beitrag:
    """Speichert einen Beitrag samt Merkmalen; ein zweiter Aufruf ändert nichts."""
    vorhanden = sitzung.scalar(select(Beitrag).where(
        Beitrag.quelle == quelle, Beitrag.extern_id == beitrag.id))
    if vorhanden:
        return vorhanden
    eintrag = Beitrag(quelle=quelle, extern_id=beitrag.id, autor=beitrag.autor,
                      zeit=beitrag.zeit, text=beitrag.text)
    sitzung.add(eintrag)       # erst zur Sitzung hinzufügen, dann Merkmale verknüpfen
    for gefunden in merkmale:
        merkmal = merkmal_holen(sitzung, gefunden)
        if merkmal not in eintrag.merkmale:
            eintrag.merkmale.append(merkmal)
    return eintrag


# ---------------------------------------------------------------------------
# Abfragen → Handbuch 10.4
# ---------------------------------------------------------------------------

def haeufigste_merkmale(sitzung: Session, art: str, anzahl: int = 10) -> list[tuple[str, int]]:
    """Welche IBAN (Telefonnummer …) taucht in den meisten Beiträgen auf?"""
    abfrage = (
        select(Merkmal.wert, func.count(fund.c.beitrag_id).label("beitraege"))
        .join(fund, fund.c.merkmal_id == Merkmal.id)
        .where(Merkmal.art == art)
        .group_by(Merkmal.id)
        .order_by(func.count(fund.c.beitrag_id).desc(), Merkmal.wert)
        .limit(anzahl)
    )
    return [(wert, zahl) for wert, zahl in sitzung.execute(abfrage)]


def beitraege_mit(sitzung: Session, wert: str) -> list[Beitrag]:
    """Alle Beiträge, in denen ein bestimmter Wert vorkommt – über die Beziehung."""
    abfrage = (select(Beitrag).join(Beitrag.merkmale).where(Merkmal.wert == wert)
               .order_by(Beitrag.zeit))
    return list(sitzung.scalars(abfrage))


def autoren_zu_merkmal(sitzung: Session, wert: str) -> list[str]:
    abfrage = (select(Beitrag.autor).distinct().join(Beitrag.merkmale)
               .where(Merkmal.wert == wert).order_by(Beitrag.autor))
    return list(sitzung.scalars(abfrage))


# ---------------------------------------------------------------------------
# Aktualisieren → Handbuch 10.5
# ---------------------------------------------------------------------------

def notiz_setzen(sitzung: Session, art: str, wert: str, notiz: str) -> Merkmal | None:
    """Objekt laden, Attribut ändern, commit – SQLAlchemy erzeugt das UPDATE selbst."""
    merkmal = sitzung.scalar(select(Merkmal).where(Merkmal.art == art, Merkmal.wert == wert))
    if merkmal is not None:
        merkmal.notiz = notiz
    return merkmal
