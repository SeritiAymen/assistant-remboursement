import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from remboursement.workflow.states import EtatDossier


@pytest.mark.parametrize("etat", EtatDossier)
def test_la_base_accepte_chaque_etat(session, etat):
    session.execute(
        text("INSERT INTO dossier (id, etat) VALUES (:id, :etat)"),
        {"id": "D-test", "etat": etat.value},
    )


def ajouter_ligne_audit(session):
    session.execute(
        text("INSERT INTO dossier (id, etat) VALUES (:id, :etat)"),
        {"id": "D-test", "etat": next(iter(EtatDossier)).value},
    )
    session.execute(
        text(
            "INSERT INTO audit (dossier_id, de, vers, acteur, motif, version) "
            "VALUES (:dossier_id, :de, :vers, :acteur, :motif, :version)"
        ),
        {
            "dossier_id": "D-test",
            "de": "RECU",
            "vers": "EXTRAIT",
            "acteur": "G006",
            "motif": None,
            "version": None,
        },
    )


def test_audit_sans_version_motif(session):
    ajouter_ligne_audit(session)


@pytest.mark.parametrize(
    "ordre",
    ["UPDATE audit SET acteur = 'G999'", "DELETE FROM audit", "TRUNCATE audit"],
)
def test_audit_en_ajout_seul(session, ordre):
    ajouter_ligne_audit(session)

    with pytest.raises(DBAPIError, match="journal d'audit en ajout seul"):
        session.execute(text(ordre))
