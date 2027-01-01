from datetime import date
from decimal import Decimal
from pathlib import Path

from remboursement.extraction.extract import extract
from remboursement.inference.fake import FakeProvider


def test_extract():
    provider = FakeProvider(
        response={
            "praticien_nom": "Eden Marchal",
            "patient_nom": "Lina Carpentier",
            "adherent_id": "A074",
            "date_soins": date(2026, 12, 11),
            "prestation": "acupuncture",
            "frais_seance": Decimal(50),
            "frais_annexes": Decimal(0),
            "total_en_chiffres": Decimal(50),
            "total_en_lettres": "cinquante",
            "mention_ajoutee": None,
        }
    )
    justificatif = extract(Path("data/justificatifs/dev/D01.pdf"), provider)

    assert justificatif.adherent_id == "A074"


class SpyProvider:
    def generate(self, instructions, data, schema):
        self.instructions = instructions  # je garde la 1re enveloppe
        self.data = data  # je garde la 2e


def test_pdf_text_is_sent_as_data():
    spy = SpyProvider()
    extract(Path("data/justificatifs/dev/D01.pdf"), spy)

    assert "Lina Carpentier" in spy.data
    assert "Lina Carpentier" not in spy.instructions
