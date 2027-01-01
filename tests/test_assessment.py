from datetime import date
from decimal import Decimal

import pytest

from remboursement.rules.pricing import load_pricing
from remboursement.workflow.assessment import instruire


def instruire_seance(session, adherent_id="T001", date_soins=date(2026, 3, 2)):
    return instruire(
        session,
        load_pricing(),
        adherent_id=adherent_id,
        praticien_id="T901",
        prestation="osteopathie",
        date_soins=date_soins,
        frais_seance=Decimal(60),
    )


@pytest.mark.parametrize(
    "date_soins, plafond",
    [(date(2025, 12, 5), "40"), (date(2026, 3, 2), "45")],
)
def test_montant_et_citation_de_la_meme_version(session, date_soins, plafond):
    resultat = instruire_seance(session, date_soins=date_soins)

    assert resultat.montant == Decimal(plafond)
    assert f"{plafond} €" in resultat.citation


def test_adherent_inconnu_abstention_sans_citation(session):
    resultat = instruire_seance(session, adherent_id="T999")

    assert resultat.decision.statut == "ABSTENIR"
    assert resultat.decision.motif == "adherent inconnu"
    assert resultat.montant is None
    assert resultat.citation is None
