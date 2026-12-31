from datetime import date
from decimal import Decimal

from sqlalchemy import ARRAY, ForeignKey, Numeric, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Adherent(Base):
    __tablename__ = "adherent"
    id: Mapped[str] = mapped_column(primary_key=True)
    nom: Mapped[str]
    formule: Mapped[str]
    date_debut: Mapped[date]
    date_fin: Mapped[date | None]


class Praticien(Base):
    __tablename__ = "praticien"
    id: Mapped[str] = mapped_column(primary_key=True)
    nom: Mapped[str]
    prestations: Mapped[list[str]] = mapped_column(ARRAY(Text))
    agree: Mapped[bool]


class Remboursement(Base):
    __tablename__ = "remboursement"

    id: Mapped[str] = mapped_column(primary_key=True)
    adherent_id: Mapped[str] = mapped_column(ForeignKey("adherent.id"))
    praticien_id: Mapped[str] = mapped_column(ForeignKey("praticien.id"))
    prestation: Mapped[str]
    date_soins: Mapped[date]
    montant_facture: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    montant_rembourse: Mapped[Decimal] = mapped_column(Numeric(8, 2))
