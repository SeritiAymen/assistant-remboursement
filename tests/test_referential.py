from datetime import date

import pytest

from remboursement.checks.models import Adherent, Praticien
from remboursement.checks.referential import trouver_adherent, trouver_praticien


def test_un_seul_praticien(session):
    session.add(
        Praticien(id="T903", nom="Nom unique", prestations=["osteopathie"], agree=True)
    )
    session.flush()

    assert trouver_praticien(session, "Nom unique") == "T903"


def test_aucun_praticien(session):
    assert trouver_praticien(session, "Personne") is None


def test_homonymes(session):
    # La fixture contient deux praticiens nommés « Praticien de test ».
    assert trouver_praticien(session, "Praticien de test") is None


def ajouter_homonyme(session):
    session.add(
        Adherent(
            id="T002",
            nom="Lina Carpentier",
            formule="Confort",
            date_debut=date(2025, 1, 1),
        )
    )
    session.flush()


@pytest.mark.parametrize("numero", [None, "T001"])
def test_adherent_retrouve(session, numero):
    assert trouver_adherent(session, "  lina   CARPENTIER ", numero) == ("T001", None)


@pytest.mark.parametrize(
    "nom, numero, motif",
    [
        ("Paul Martin", None, "aucun adhérent à ce nom"),
        ("Paul Martin", "T001", "le numéro d'adhérent ne correspond pas au nom"),
        ("Lina Carpentier", "T999", "le numéro d'adhérent ne correspond pas au nom"),
    ],
)
def test_adherent_non_identifie(session, nom, numero, motif):
    assert trouver_adherent(session, nom, numero) == (None, motif)


def test_homonymes_abstention_sauf_si_le_numero_tranche(session):
    ajouter_homonyme(session)

    assert trouver_adherent(session, "Lina Carpentier", None) == (
        None,
        "plusieurs adhérents portent ce nom",
    )
    assert trouver_adherent(session, "Lina Carpentier", "T002") == ("T002", None)
