import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from remboursement.workflow.journal import (
    Audit,
    ConflictError,
    Dossier,
    creer_dossier,
    transition,
)
from remboursement.workflow.states import EtatDossier


def lignes(session):
    requete = select(Audit).where(Audit.dossier_id == "D-test").order_by(Audit.id)
    return [(a.de, a.vers, a.acteur) for a in session.scalars(requete)]


def etat(session):
    return session.scalars(select(Dossier.etat).where(Dossier.id == "D-test")).one()


def avancer(session, actuel, nouveau, acteur="systeme"):
    return transition(session, "D-test", actuel, nouveau, acteur)


def test_transition_change_l_etat_et_ecrit_le_journal(session):
    creer_dossier(session, "D-test")

    avancer(session, EtatDossier.RECU, EtatDossier.EXTRAIT)

    assert etat(session) == EtatDossier.EXTRAIT
    assert lignes(session) == [("RECU", "EXTRAIT", "systeme")]


def test_transition_interdite_n_ecrit_rien(session):
    creer_dossier(session, "D-test")

    with pytest.raises(ValueError):
        avancer(session, EtatDossier.RECU, EtatDossier.VALIDE)

    assert etat(session) == EtatDossier.RECU
    assert lignes(session) == []


def test_transition_rejouee_leve_un_conflit(session):
    creer_dossier(session, "D-test")
    avancer(session, EtatDossier.RECU, EtatDossier.EXTRAIT, acteur="G001")

    with pytest.raises(ConflictError, match="G001"):
        avancer(session, EtatDossier.RECU, EtatDossier.EXTRAIT, acteur="G002")

    assert len(lignes(session)) == 1


def test_sans_journal_pas_de_changement_d_etat(session):
    creer_dossier(session, "D-test")

    # La base refuse une ligne sans acteur : l'état doit être annulé avec elle.
    with pytest.raises(IntegrityError), session.begin_nested():
        avancer(session, EtatDossier.RECU, EtatDossier.EXTRAIT, acteur=None)

    assert etat(session) == EtatDossier.RECU
    assert lignes(session) == []
