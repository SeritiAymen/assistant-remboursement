"""Instruit un dossier et enregistre sa décision."""

from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

from sqlalchemy.orm import Session

from remboursement.extraction.extract import ExtractionError, extract_local
from remboursement.extraction.models import Justificatif
from remboursement.rules.pricing import load_pricing
from remboursement.workflow.enregistrement import Proposition, enregistrer
from remboursement.workflow.pipeline import controler, proposer
from remboursement.workflow.states import EtatDossier
from remboursement.workflow.validation import DecisionError, decider, montant_a_payer

MODELE = "qwen3.5:9b"


def extraire_local(path: Path, modele: str = MODELE) -> Justificatif:
    return extract_local(path, modele)


class ModeleIndisponibleError(Exception):
    """Le service d'inférence ne répond pas : rien ne doit être enregistré."""


def exiger_le_modele(
    extraire: Callable[[Path], Justificatif],
) -> Callable[[Path], Justificatif]:
    """Même extraction, mais une panne du service remonte au lieu d'une abstention."""

    def extraire_ou_echouer(path: Path) -> Justificatif:
        try:
            return extraire(path)
        except ExtractionError as error:
            # Sinon la facture est en cause : le dossier reste à examiner.
            if not error.service_indisponible:
                raise
            raise ModeleIndisponibleError(
                "Modèle indisponible : redéposez le dossier plus tard."
            ) from error

    return extraire_ou_echouer


def montant_annonce(
    session: Session, proposition: Proposition
) -> tuple[Decimal | None, str | None]:
    """Montant que la validation paierait, ou la raison pour laquelle elle échouerait."""
    try:
        return montant_a_payer(session, load_pricing(), proposition), None
    except (DecisionError, ValueError) as error:
        return None, str(error)


def instruire_dossier(
    session: Session,
    dossier_id: str,
    path: Path,
    extraire: Callable[[Path], Justificatif],
) -> None:
    """Extrait, contrôle, propose et enregistre. Ne fait pas de commit."""
    pricing = load_pricing()
    resultat = proposer(session, pricing, controler(path, extraire))
    enregistrer(session, dossier_id, path, resultat, pricing)


def decider_dossier(
    session: Session,
    dossier_id: str,
    decision: EtatDossier,
    acteur: str,
    numero: int,
    motif: str | None = None,
) -> None:
    """Applique la décision d'un gestionnaire. Ne fait pas de commit."""
    try:
        decider(session, load_pricing(), dossier_id, decision, acteur, numero, motif)
    except ValueError as error:  # passage d'état interdit
        raise DecisionError(str(error)) from error
