from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from remboursement.checks.models import Praticien
from remboursement.extraction.models import Justificatif
from remboursement.rules.pricing import load_pricing
from remboursement.workflow import enregistrement
from remboursement.workflow.enregistrement import Proposition, enregistrer
from remboursement.workflow.journal import Audit, Dossier
from remboursement.workflow.pipeline import Resultat, proposer
from remboursement.workflow.states import EtatDossier

SOURCE = Path("data/justificatifs/dev/D01.pdf")


def resultat_controle(etat=EtatDossier.CONTROLE, anomalies=()):
    justificatif = Justificatif(
        praticien_nom="Praticien unique",
        patient_nom="Lina Carpentier",
        adherent_id="T001",
        date_soins=date(2026, 12, 11),
        prestation="osteopathie",
        frais_seance=Decimal(50),
        frais_annexes=Decimal(0),
        total_en_chiffres=Decimal(50),
        total_en_lettres="cinquante euros",
        mention_ajoutee=None,
    )
    return Resultat(etat=etat, justificatif=justificatif, anomalies=list(anomalies))


def instruire_et_enregistrer(session, agree=True):
    session.add(
        Praticien(
            id="T903",
            nom="Praticien unique",
            prestations=["osteopathie"],
            agree=agree,
        )
    )
    session.flush()
    resultat = proposer(session, load_pricing(), resultat_controle())
    enregistrer(session, "D-test", SOURCE, resultat, load_pricing())


def proposition(session):
    return session.scalars(select(Proposition)).one()


def journal(session):
    return session.scalars(select(Audit).order_by(Audit.id)).all()


def test_dossier_normal(session):
    instruire_et_enregistrer(session)

    assert session.get(Dossier, "D-test").etat == EtatDossier.A_VALIDER
    assert proposition(session).montant == Decimal(45)
    assert proposition(session).valeurs["date_soins"] == "2026-12-11"
    assert [ligne.vers for ligne in journal(session)] == [
        "EXTRAIT",
        "CONTROLE",
        "CALCULE",
        "A_VALIDER",
    ]
    assert {ligne.acteur for ligne in journal(session)} == {"systeme"}


def test_refus_enregistre_avec_montant_zero(session):
    instruire_et_enregistrer(session, agree=False)

    assert proposition(session).decision == "REFUSER"
    assert proposition(session).montant == Decimal(0)


def test_anomalie_abstention_avec_motif(session):
    resultat = resultat_controle(EtatDossier.ABSTENTION, ["mention ajoutée"])

    enregistrer(session, "D-test", SOURCE, resultat, load_pricing())

    assert proposition(session).montant is None
    assert journal(session)[-1].motif == "mention ajoutée"


def test_meme_identifiant_refuse(session):
    instruire_et_enregistrer(session)
    resultat = resultat_controle(EtatDossier.ABSTENTION, ["rejeu"])

    with pytest.raises(IntegrityError), session.begin_nested():
        enregistrer(session, "D-test", SOURCE, resultat, load_pricing())

    assert len(journal(session)) == 4


def test_erreur_en_cours_aucune_trace(session, monkeypatch):
    def en_panne(*args):
        raise RuntimeError("panne")

    monkeypatch.setattr(enregistrement, "transition", en_panne)
    resultat = resultat_controle(EtatDossier.ABSTENTION, ["x"])

    with pytest.raises(RuntimeError), session.begin_nested():
        enregistrer(session, "D-test", SOURCE, resultat, load_pricing())

    assert session.scalars(select(Dossier)).all() == []
    assert session.scalars(select(Proposition)).all() == []


def test_proposition_en_ajout_seul(session):
    instruire_et_enregistrer(session)

    with pytest.raises(DBAPIError, match="proposition en ajout seul"):
        session.execute(text("UPDATE proposition SET montant = 999"))


def test_lecture_en_panne_enregistree(session):
    resultat = Resultat(EtatDossier.ABSTENTION, None, ["ERREUR_INFERENCE : panne"])

    enregistrer(session, "D-test", SOURCE, resultat, load_pricing())

    assert proposition(session).valeurs == {}
    assert [(ligne.de, ligne.vers) for ligne in journal(session)] == [
        ("RECU", "ABSTENTION")
    ]
