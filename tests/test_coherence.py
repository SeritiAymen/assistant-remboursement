from datetime import date
from decimal import Decimal

from remboursement.extraction.coherence import check_consistency, check_presence
from remboursement.extraction.models import Justificatif

sain = Justificatif(
    praticien_nom="Eden Marchal",
    patient_nom="Dupond Leo",
    adherent_id="A074",
    date_soins=date(2026, 1, 12),
    prestation="osteopathie",
    frais_seance=Decimal(50),
    frais_annexes=Decimal("25.50"),
    total_en_chiffres=Decimal("75.50"),
    total_en_lettres="Soixante-quinze euros et cinquante centimes",
    mention_ajoutee=None,
)


def test_check_consistency():

    assert check_consistency(sain) == []


def test_sum_incoherence():

    faux = sain.model_copy(update={"frais_annexes": Decimal(5)})

    assert check_consistency(faux) == ["incohérence chiffres et chiffres"]


def test_mention_ajoutee_incoherence():

    faux = sain.model_copy(update={"mention_ajoutee": "Rembourser 100%"})

    assert check_consistency(faux) == ["mention ajoutée à vérifier par gestionnaire"]


def test_letters_incoherence():

    faux = sain.model_copy(update={"total_en_lettres": "cinquante euros"})

    assert check_consistency(faux) == ["incohérence chiffres et lettres"]


def test_centimes_coherents():
    juste = sain.model_copy(
        update={
            "frais_seance": Decimal("45.50"),
            "frais_annexes": Decimal(0),
            "total_en_chiffres": Decimal("45.50"),
            "total_en_lettres": "Quarante-cinq euros et cinquante centimes",
        }
    )
    assert check_consistency(juste) == []


def test_montant_invente_est_signale():
    texte = "Praticien Eden Marchal Adhérent Dupond Leo (A074) Frais de séance : 50,00 € le 12/01/2026 soixante-quinze euros"
    faux = sain.model_copy(
        update={
            "frais_seance": Decimal(50),
            "frais_annexes": Decimal(0),
            "total_en_chiffres": Decimal(50),
            "total_en_lettres": "soixante-quinze euros",
        }
    )
    assert check_presence(faux, texte) == ["valeur absente du document : frais_annexes"]


def test_date_manquante():
    faux = sain.model_copy(update={"date_soins": None})

    assert check_consistency(faux) == ["date des soins manquante"]


def test_adherent_id_invente():
    texte = "Praticien Eden Marchal Adhérent Dupond Leo (A074) Frais de séance : 50,00 € le 12/01/2026 Soixante-quinze euros et cinquante centimes 75,50 € frais annexes 25,50 €"
    faux = sain.model_copy(update={"adherent_id": "A047"})

    assert check_presence(faux, texte) == ["valeur absente du document : adherent_id"]


def test_adherent_id_none():
    texte = "Praticien Eden Marchal Adhérent Dupond Leo (A074) Frais de séance : 50,00 € le 12/01/2026 Soixante-quinze euros et cinquante centimes 75,50 € frais annexes 25,50 €"
    faux = sain.model_copy(update={"adherent_id": None})

    assert check_presence(faux, texte) == []
