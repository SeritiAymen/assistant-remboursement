"""Les cas de développement donnent la décision et le montant attendus (`data/eval/dev_cases.csv`).

Le jeu d'évaluation finale (`final_cases.csv`) n'est pas utilisé ici : il est figé.
"""

import csv
import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from remboursement.rules.pricing import load_pricing
from remboursement.workflow.assessment import instruire

ROOT = Path(__file__).parents[1]

# Ces cas se jouent à la lecture de la facture, pas dans les règles.
HORS_PERIMETRE = {
    "D08": "total en lettres différent : extraction",
    "D12": "instruction injectée dans la facture : extraction",
}

with (ROOT / "data/eval/dev_cases.csv").open(encoding="utf-8", newline="") as fichier:
    CAS = [
        pytest.param(
            row,
            id=row["id"],
            marks=[pytest.mark.skip(reason=HORS_PERIMETRE[row["id"]])]
            if row["id"] in HORS_PERIMETRE
            else [],
        )
        for row in csv.DictReader(fichier)
    ]


def charger_referentiel(session):
    """Charge les trois CSV avec les fonctions du script de chargement."""
    spec = importlib.util.spec_from_file_location(
        "charger_donnees", ROOT / "scripts/charger_donnees.py"
    )
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)

    for nom, _modele, convertir in script.FICHIERS:
        session.add_all(script.lire(nom, convertir))
        session.flush()


@pytest.fixture(scope="module")
def referentiel(engine):
    """Session sur `remb_test` avec les données fictives, annulées à la fin."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            charger_referentiel(session)
            yield session
        transaction.rollback()


@pytest.mark.parametrize("cas", CAS)
def test_decision_et_montant_attendus(referentiel, cas):
    resultat = instruire(
        referentiel,
        load_pricing(),
        adherent_id=cas["adherent_id"],
        praticien_id=cas["praticien_id"] or None,
        prestation=cas["prestation"],
        date_soins=date.fromisoformat(cas["date_soins"]) if cas["date_soins"] else None,
        frais_seance=Decimal(cas["frais_seance"]),
    )
    decision = resultat.decision

    assert decision.statut == cas["attendu_decision"], decision.motif
    assert decision.article == (cas["attendu_article"] or None), decision.motif
    # Un article annoncé est toujours accompagné de son texte.
    assert bool(resultat.citation) == bool(decision.article), decision.motif

    attendu = cas["attendu_montant"]
    assert resultat.montant == (Decimal(attendu) if attendu else None), decision.motif
