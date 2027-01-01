from datetime import date

import pytest

from remboursement.rules.pricing import load_pricing
from remboursement.workflow.citations import citer


@pytest.mark.parametrize(
    "date_soins, plafond",
    [(date(2025, 12, 5), "40 €"), (date(2026, 1, 1), "45 €")],
)
def test_citation_selon_la_date_des_soins(date_soins, plafond):
    passage = citer("Confort", date_soins, "3", load_pricing())

    assert plafond in passage


@pytest.mark.parametrize(
    "formule, date_soins, article",
    [
        ("Confort", date(2024, 1, 1), "3"),  # aucun contrat à cette date
        ("Confort", None, "3"),
        ("Confort", date(2026, 1, 1), None),
        (None, date(2026, 1, 1), "3"),
        ("Confort", date(2026, 1, 1), "9"),  # article absent du contrat
    ],
)
def test_abstention(formule, date_soins, article):
    assert citer(formule, date_soins, article, load_pricing()) is None
