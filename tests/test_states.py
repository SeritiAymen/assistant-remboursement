import pytest

from remboursement.workflow.states import EtatDossier, changer_etat


def test_passage_autorise():
    assert changer_etat(EtatDossier.RECU, EtatDossier.EXTRAIT) == EtatDossier.EXTRAIT


def test_etat_final():

    with pytest.raises(ValueError):
        changer_etat(EtatDossier.VALIDE, EtatDossier.EXTRAIT)


def test_passage_interdit():

    with pytest.raises(ValueError):
        changer_etat(EtatDossier.CALCULE, EtatDossier.VALIDE)
