"""Base de test PostgreSQL pour les tests qui lisent l'historique.

Chaque test tourne dans une transaction annulée à la fin : rien n'est conservé.
"""

import os
from argparse import Namespace
from datetime import date
from decimal import Decimal
from itertools import count
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session

from remboursement.checks.models import Adherent, Praticien, Remboursement

ROOT = Path(__file__).parents[1]


@pytest.fixture(scope="session")
def engine():
    if "DB_TEST_MIGRATEUR_PASSWORD" not in os.environ:
        pytest.skip("base de test non configurée")
    command.upgrade(
        Config(ROOT / "alembic.ini", cmd_opts=Namespace(x=["env=test"])), "head"
    )
    url = URL.create(
        "postgresql+psycopg",
        username="migrateur",
        password=os.environ["DB_TEST_MIGRATEUR_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=5433,
        database="remb_test",
    )
    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    """Session avec un adhérent (T001, Lina Carpentier) et deux praticiens (T901, T902)."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            session.add(
                Adherent(
                    id="T001",
                    nom="Lina Carpentier",
                    formule="Confort",
                    date_debut=date(2025, 1, 1),
                )
            )
            for praticien_id in ("T901", "T902"):
                session.add(
                    Praticien(
                        id=praticien_id,
                        nom="Praticien de test",
                        prestations=["osteopathie", "acupuncture"],
                        agree=True,
                    )
                )
            session.flush()
            yield session
        transaction.rollback()


@pytest.fixture
def ajouter_remboursement(session):
    """Ajoute un remboursement passé à l'adhérent T001."""
    numeros = count(1)

    def ajouter(date_soins, praticien_id="T901", prestation="osteopathie"):
        session.add(
            Remboursement(
                id=f"T{next(numeros):04}",
                adherent_id="T001",
                praticien_id=praticien_id,
                prestation=prestation,
                date_soins=date_soins,
                montant_facture=Decimal("50.00"),
                montant_rembourse=Decimal("40.00"),
            )
        )
        session.flush()

    return ajouter
