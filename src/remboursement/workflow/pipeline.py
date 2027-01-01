from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from sqlalchemy.orm import Session

from remboursement.checks.referential import trouver_adherent, trouver_praticien
from remboursement.extraction.coherence import (
    MENTION_AJOUTEE,
    check_consistency,
    check_presence,
    ligne_inconnue,
)
from remboursement.extraction.extract import ExtractionError
from remboursement.extraction.models import Justificatif
from remboursement.extraction.reader import read_text
from remboursement.rules.pricing import Pricing
from remboursement.workflow.assessment import Assessment, instruire
from remboursement.workflow.states import EtatDossier, changer_etat


@dataclass(frozen=True)
class Resultat:
    etat: EtatDossier
    justificatif: Justificatif | None  # None si la lecture a échoué
    anomalies: list[str]
    assessment: Assessment | None = None


def controler(path: Path, extraire: Callable[[Path], Justificatif]) -> Resultat:
    """Extrait le justificatif et le contrôle ; toute anomalie mène à ABSTENTION."""
    etat = EtatDossier.RECU

    try:
        justificatif = extraire(path)
    except ExtractionError as error:
        return Resultat(
            etat=changer_etat(etat, EtatDossier.ABSTENTION),
            justificatif=None,
            anomalies=[f"{error.categorie} : {error}"],
        )
    etat = changer_etat(etat, EtatDossier.EXTRAIT)

    texte = read_text(path)
    anomalies = check_consistency(justificatif) + check_presence(justificatif, texte)
    # Seconde barrière : le modèle peut oublier de signaler la mention.
    if ligne_inconnue(texte) and MENTION_AJOUTEE not in anomalies:
        anomalies.append(MENTION_AJOUTEE)
    etat = changer_etat(etat, EtatDossier.CONTROLE)
    if anomalies:
        etat = changer_etat(etat, EtatDossier.ABSTENTION)

    return Resultat(etat=etat, justificatif=justificatif, anomalies=anomalies)


def proposer(session: Session, pricing: Pricing, resultat: Resultat) -> Resultat:

    if resultat.etat == EtatDossier.ABSTENTION:
        return resultat

    adherent_id, motif = trouver_adherent(
        session,
        resultat.justificatif.patient_nom,
        resultat.justificatif.adherent_id,
    )
    if adherent_id is None:
        nouvel_etat = changer_etat(resultat.etat, EtatDossier.ABSTENTION)
        return replace(resultat, etat=nouvel_etat, anomalies=[motif])
    # L'identifiant retrouvé est conservé : la validation et le paiement le relisent.
    justificatif = resultat.justificatif.model_copy(update={"adherent_id": adherent_id})
    resultat = replace(resultat, justificatif=justificatif)

    praticien_id = trouver_praticien(session, resultat.justificatif.praticien_nom)

    assessment = instruire(
        session,
        pricing,
        resultat.justificatif.adherent_id,
        praticien_id,
        resultat.justificatif.prestation,
        resultat.justificatif.date_soins,
        resultat.justificatif.frais_seance,
    )

    if assessment.decision.statut == "ABSTENIR":
        nouvel_etat = changer_etat(resultat.etat, EtatDossier.ABSTENTION)
        return replace(resultat, etat=nouvel_etat, assessment=assessment)

    nouvel_etat = changer_etat(resultat.etat, EtatDossier.CALCULE)
    nouvel_etat = changer_etat(nouvel_etat, EtatDossier.A_VALIDER)

    return replace(resultat, etat=nouvel_etat, assessment=assessment)
