"""Enregistre en base un dossier instruit : sa proposition et son journal."""

import hashlib
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import DateTime, ForeignKey, Numeric, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column

from remboursement.checks.models import Base
from remboursement.rules.pricing import Pricing, find_version
from remboursement.workflow.journal import creer_dossier, transition
from remboursement.workflow.pipeline import Resultat
from remboursement.workflow.states import EtatDossier

# Étapes à rejouer depuis RECU, selon l'état final du résultat.
CHEMINS = {
    EtatDossier.ABSTENTION: [
        EtatDossier.EXTRAIT,
        EtatDossier.CONTROLE,
        EtatDossier.ABSTENTION,
    ],
    EtatDossier.A_VALIDER: [
        EtatDossier.EXTRAIT,
        EtatDossier.CONTROLE,
        EtatDossier.CALCULE,
        EtatDossier.A_VALIDER,
    ],
}


class Proposition(Base):
    __tablename__ = "proposition"
    id: Mapped[int] = mapped_column(primary_key=True)
    dossier_id: Mapped[str] = mapped_column(ForeignKey("dossier.id"))
    numero: Mapped[int]
    source: Mapped[str]
    source_empreinte: Mapped[str]
    valeurs: Mapped[dict] = mapped_column(JSONB)
    anomalies: Mapped[list] = mapped_column(JSONB)
    decision: Mapped[str | None]
    motif: Mapped[str | None]
    article: Mapped[str | None]
    citation: Mapped[str | None]
    montant: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    version_bareme: Mapped[str | None]
    empreinte_bareme: Mapped[str]
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


def empreinte(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def version_bareme(pricing: Pricing, date_soins: date | None) -> str | None:
    if date_soins is None:
        return None
    try:
        return find_version(pricing, date_soins)
    except ValueError:  # date antérieure à tous les barèmes
        return None


def enregistrer(
    session: Session, dossier_id: str, path: Path, resultat: Resultat, pricing: Pricing
) -> None:
    """Écrit le dossier, sa proposition et son journal. Ne fait pas de commit."""
    if resultat.etat not in CHEMINS:
        raise ValueError(f"État non enregistrable : {resultat.etat}")

    assessment = resultat.assessment  # None si abstention dès la lecture
    decision = assessment.decision if assessment else None

    justificatif = resultat.justificatif  # None si la lecture a échoué
    chemin = CHEMINS[resultat.etat]
    if justificatif is None:
        chemin = [EtatDossier.ABSTENTION]

    creer_dossier(session, dossier_id)

    numero = 1
    session.add(
        Proposition(
            dossier_id=dossier_id,
            numero=numero,
            source=str(path),
            source_empreinte=empreinte(path),
            valeurs=justificatif.model_dump(mode="json") if justificatif else {},
            anomalies=resultat.anomalies,
            decision=decision.statut if decision else None,
            motif=decision.motif if decision else None,
            article=decision.article if decision else None,
            citation=assessment.citation if assessment else None,
            montant=assessment.montant if assessment else None,
            version_bareme=version_bareme(
                pricing, justificatif.date_soins if justificatif else None
            ),
            empreinte_bareme=pricing.fingerprint,
        )
    )
    session.flush()

    actuel = EtatDossier.RECU
    for nouveau in chemin:
        motif = None
        if nouveau == EtatDossier.ABSTENTION:
            motif = decision.motif if decision else ", ".join(resultat.anomalies)
        version = str(numero) if nouveau == EtatDossier.CALCULE else None
        actuel = transition(
            session, dossier_id, actuel, nouveau, "systeme", motif, version
        )
