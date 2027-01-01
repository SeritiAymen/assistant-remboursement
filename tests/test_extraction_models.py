from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from remboursement.extraction.models import Justificatif


def test_healthy_model():
    model = Justificatif(
        praticien_nom="Eden Marchal",
        patient_nom="Dupond",
        adherent_id="A074",
        date_soins=date(2026, 1, 12),
        prestation="osteopathie",
        frais_seance=Decimal(50),
        frais_annexes=Decimal(0),
        total_en_chiffres=Decimal(50),
        total_en_lettres="cinquante",
        mention_ajoutee=None,
    )
    assert isinstance(model, Justificatif)


def test_refuse_montant_negatif():
    with pytest.raises(ValidationError, match="frais_seance"):
        Justificatif(
            praticien_nom="Eden Marchal",
            patient_nom="Dupond",
            adherent_id="A074",
            date_soins=date(2026, 1, 12),
            prestation="osteopathie",
            frais_seance=Decimal(-50),
            frais_annexes=Decimal(0),
            total_en_chiffres=Decimal(50),
            total_en_lettres="cinquante",
            mention_ajoutee=None,
        )


def test_missing_argument():
    with pytest.raises(ValidationError, match="total_en_chiffres"):
        Justificatif(
            praticien_nom="Eden Marchal",
            patient_nom="Dupond",
            adherent_id="A074",
            date_soins=date(2026, 1, 12),
            prestation="osteopathie",
            frais_seance=Decimal(50),
            frais_annexes=Decimal(0),
            total_en_lettres="cinquante",
            mention_ajoutee=None,
        )
