"""Charge les CSV de `data/referentiel/` dans la base de développement.

Lancement : uv run --env-file .env python scripts/charger_donnees.py
Relançable : une ligne déjà présente est mise à jour, jamais dupliquée.
"""

import csv
import os
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import URL, create_engine, func, select
from sqlalchemy.orm import Session

from remboursement.checks.models import Adherent, Praticien, Remboursement

DATA = Path(__file__).parents[1] / "data" / "referentiel"


def adherent(row):
    return Adherent(
        id=row["id"],
        nom=row["nom"],
        formule=row["formule"],
        date_debut=date.fromisoformat(row["date_debut"]),
        date_fin=date.fromisoformat(row["date_fin"]) if row["date_fin"] else None,
    )


def praticien(row):
    if row["agree"] not in ("oui", "non"):
        raise ValueError(f"{row['id']} : valeur `agree` inconnue : {row['agree']!r}")
    return Praticien(
        id=row["id"],
        nom=row["nom"],
        # plusieurs prestations : séparées par « ; »
        prestations=row["prestations"].split(";"),
        agree=row["agree"] == "oui",
    )


def remboursement(row):
    return Remboursement(
        id=row["id"],
        adherent_id=row["adherent_id"],
        praticien_id=row["praticien_id"],
        prestation=row["prestation"],
        date_soins=date.fromisoformat(row["date_soins"]),
        montant_facture=Decimal(row["montant_facture"]),
        montant_rembourse=Decimal(row["montant_rembourse"]),
    )


# L'ordre compte : un remboursement désigne un adhérent et un praticien.
FICHIERS = [
    ("adherents.csv", Adherent, adherent),
    ("praticiens.csv", Praticien, praticien),
    ("remboursements.csv", Remboursement, remboursement),
]


def lire(nom, convertir):
    with (DATA / nom).open(encoding="utf-8", newline="") as fichier:
        return [convertir(row) for row in csv.DictReader(fichier)]


def main():
    url = URL.create(
        "postgresql+psycopg",
        username="app",
        password=os.environ["DB_DEV_APP_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=5432,
        database="remb_dev",
    )
    # `begin` : une seule transaction, annulée en entier à la moindre erreur
    with Session(create_engine(url)) as session, session.begin():
        for nom, modele, convertir in FICHIERS:
            # lues en une requête, pour éviter un aller-retour par ligne
            existantes = {ligne.id: ligne for ligne in session.scalars(select(modele))}
            for objet in lire(nom, convertir):
                if objet.id in existantes:
                    session.merge(objet)
                else:
                    session.add(objet)
            session.flush()
            total = session.scalar(select(func.count()).select_from(modele))
            print(f"{modele.__tablename__} : {total} lignes")


if __name__ == "__main__":
    main()
