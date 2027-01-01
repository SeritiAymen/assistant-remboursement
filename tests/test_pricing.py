import hashlib
from datetime import date
from decimal import Decimal

import pytest

from remboursement.rules.pricing import (
    PRICING_FILE,
    compute_reimbursement,
    load_pricing,
)


@pytest.mark.parametrize(
    "plan, care_date, session_fee, amount, reason",
    [
        ("Premium", date(2026, 12, 11), "50.00", "50.00", None),  # D01
        ("Confort", date(2026, 12, 3), "60.00", "45.00", "Plafond atteint"),  # D02
        ("Confort", date(2025, 12, 5), "55.00", "40.00", "Plafond atteint"),  # D06
        ("Essentielle", date(2026, 12, 18), "45.00", "35.00", "Plafond atteint"),  # D07
        ("Essentielle", date(2026, 12, 6), "40.00", "35.00", "Plafond atteint"),  # D14
        ("Confort", date(2026, 12, 3), "45.00", "45.00", None),  # frais = plafond
    ],
)
def test_compute_amount(plan, care_date, session_fee, amount, reason):
    result = compute_reimbursement(
        load_pricing(), plan, care_date, Decimal(session_fee)
    )

    assert result.amount == Decimal(amount)
    assert result.reason == reason


def test_unknown_version():
    with pytest.raises(ValueError):
        compute_reimbursement(
            load_pricing(), "Essentielle", date(2024, 12, 5), Decimal("50.00")
        )


def test_result_carries_pricing_fingerprint():
    expected = hashlib.sha256(PRICING_FILE.read_bytes()).hexdigest()
    result = compute_reimbursement(
        load_pricing(), "Confort", date(2026, 12, 3), Decimal("45.00")
    )

    assert result.pricing_hash == expected
