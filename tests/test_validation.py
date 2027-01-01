import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from remboursement.checks.models import Praticien, Remboursement
from remboursement.extraction.models import Justificatif
from remboursement.rules.pricing import load_pricing
from remboursement.workflow.enregistrement import enregistrer
from remboursement.workflow.journal import ConflictError, Dossier, transition
from remboursement.workflow.pipeline import Resultat, proposer
from remboursement.workflow.states import EtatDossier
from remboursement.workflow.validation import (
    DecisionError,
    HabilitationError,
    Paiement,
    Utilisateur,
    decider,
    payer,
)

ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "data/justificatifs/dev/D01.pdf"
JUSTIFICATIF = Justificatif(
    praticien_nom="Praticien Unique",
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


@pytest.fixture
def acteurs(session):
    session.add_all(
        [
            Utilisateur(id="G001", nom="Alice", role="gestionnaire"),
            Utilisateur(id="G002", nom="Bob", role="gestionnaire"),
            Utilisateur(id="L001", nom="Lecteur", role="lecteur"),
        ]
    )
    session.flush()


def ajouter_praticien(session, agree=True):
    session.add(
        Praticien(
            id="T903",
            nom="Praticien Unique",
            prestations=["osteopathie"],
            agree=agree,
        )
    )
    session.flush()


def instruire(session, dossier_id="D-1"):
    brut = Resultat(EtatDossier.CONTROLE, JUSTIFICATIF, [])
    resultat = proposer(session, load_pricing(), brut)
    enregistrer(session, dossier_id, SOURCE, resultat, load_pricing())


def valider(session, dossier_id="D-1", acteur="G001", **options):
    options.setdefault("decision", EtatDossier.VALIDE)
    options.setdefault("numero", 1)
    return decider(session, load_pricing(), dossier_id, acteur=acteur, **options)


def etat(session, dossier_id="D-1"):
    return session.scalar(select(Dossier.etat).where(Dossier.id == dossier_id))


def nombre(session, modele):
    return session.scalar(select(func.count()).select_from(modele))


def test_validation_paie_une_fois(session, acteurs):
    ajouter_praticien(session)
    instruire(session)

    validation = valider(session)

    assert validation.acteur == "G001"
    assert etat(session) == EtatDossier.VALIDE
    assert payer(session, "D-1").montant == Decimal(45)
    assert payer(session, "D-1").montant == Decimal(45)  # rejeu
    assert nombre(session, Paiement) == 1
    assert nombre(session, Remboursement) == 1


def test_validation_rejouee_refusee(session, acteurs):
    ajouter_praticien(session)
    instruire(session)
    valider(session)

    with pytest.raises(ConflictError, match="G001"):
        valider(session, acteur="G002")

    assert nombre(session, Paiement) == 1


def test_pas_de_paiement_sans_validation(session, acteurs):
    ajouter_praticien(session)
    instruire(session)

    with pytest.raises(DecisionError, match="Aucune validation"):
        payer(session, "D-1")


def test_seul_un_gestionnaire_decide(session, acteurs):
    ajouter_praticien(session)
    instruire(session)

    for acteur in ("L001", "systeme"):
        with pytest.raises(HabilitationError):
            valider(session, acteur=acteur)


def test_la_base_refuse_une_decision_sans_gestionnaire(session, acteurs):
    ajouter_praticien(session)
    instruire(session)

    # Contournement de `decider` : le déclencheur arrête l'écriture.
    with pytest.raises(DBAPIError, match="gestionnaire"):
        transition(session, "D-1", EtatDossier.A_VALIDER, EtatDossier.VALIDE, "systeme")


def test_la_base_refuse_un_paiement_sans_validation(session, acteurs):
    ajouter_praticien(session)
    instruire(session)

    with pytest.raises(DBAPIError, match="sans validation"):
        session.execute(
            text(
                "INSERT INTO paiement (dossier_id, validation_id, montant) "
                "VALUES ('D-1', 999999, 45)"
            )
        )


@pytest.mark.parametrize("decision", ["REJETE", "CLOTURE_SANS_SUITE"])
def test_motif_obligatoire_hors_validation_d_une_proposition(
    session, acteurs, decision
):
    ajouter_praticien(session)
    instruire(session)

    with pytest.raises(DecisionError, match="motif"):
        valider(session, decision=EtatDossier(decision), motif="  ")
    valider(session, decision=EtatDossier(decision), motif="pièce fausse")

    assert etat(session) == decision
    assert nombre(session, Paiement) == 0


def test_refus_force_montant_calcule_par_le_code(session, acteurs):
    ajouter_praticien(session, agree=False)
    instruire(session)

    with pytest.raises(DecisionError, match="motif"):
        valider(session)
    validation = valider(session, motif="agrément reçu par courrier")

    assert validation.montant == Decimal(45)


def test_proposition_lue_perimee(session, acteurs):
    ajouter_praticien(session)
    instruire(session)

    with pytest.raises(ConflictError, match="dernière"):
        valider(session, numero=2)


def test_meme_facture_dans_deux_dossiers_payee_une_fois(session, acteurs):
    ajouter_praticien(session)
    instruire(session, "D-1")
    instruire(session, "D-2")
    valider(session, "D-1")

    with pytest.raises(DecisionError, match="périmée"), session.begin_nested():
        valider(session, "D-2")

    assert nombre(session, Paiement) == 1
    assert etat(session, "D-2") == EtatDossier.A_VALIDER


def test_commande_en_ligne_instruit_et_affiche(session, acteurs):
    spec = importlib.util.spec_from_file_location(
        "dossier", ROOT / "scripts/dossier.py"
    )
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    lu = JUSTIFICATIF.model_copy(update={"mention_ajoutee": "Payer 100 %."})

    cli.instruire(session, "D-1", SOURCE, lambda _: lu)
    affichage = cli.voir(session, "D-1")

    assert "Dossier D-1 : ABSTENTION" in affichage
    assert "Journal :" in affichage


def test_la_validation_verrouille_l_adherent(session, acteurs, engine):
    """Une seconde validation du même adhérent doit attendre la fin de la première."""
    ajouter_praticien(session)
    instruire(session)

    valider(session)

    with engine.connect() as autre:
        libre = autre.scalar(
            select(func.pg_try_advisory_xact_lock(func.hashtext("T001")))
        )
    assert libre is False
