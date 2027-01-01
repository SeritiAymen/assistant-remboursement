"""État des dossiers et journal d'audit.

L'état et sa ligne d'audit sont écrits dans la transaction de l'appelant :
c'est lui qui valide (`commit`) ou annule les deux ensemble.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func, select, update
from sqlalchemy.orm import Mapped, Session, mapped_column

from remboursement.checks.models import Base
from remboursement.workflow.states import EtatDossier, changer_etat


class Dossier(Base):
    __tablename__ = "dossier"
    id: Mapped[str] = mapped_column(primary_key=True)
    etat: Mapped[str]


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    dossier_id: Mapped[str] = mapped_column(ForeignKey("dossier.id"))
    de: Mapped[str]
    vers: Mapped[str]
    acteur: Mapped[str]
    quand: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    motif: Mapped[str | None]
    version: Mapped[str | None]


class ConflictError(Exception):
    """Le dossier n'est plus dans l'état attendu."""


def creer_dossier(session: Session, dossier_id: str) -> None:
    session.add(Dossier(id=dossier_id, etat=EtatDossier.RECU))
    session.flush()


def transition(
    session: Session,
    dossier_id: str,
    actuel: EtatDossier,
    nouveau: EtatDossier,
    acteur: str,
    motif: str | None = None,
    version: str | None = None,
) -> EtatDossier:
    """Change l'état d'un dossier et l'inscrit au journal.

    `actuel` est l'état que l'appelant a vu : s'il a changé entre-temps,
    rien n'est écrit.
    """
    changer_etat(actuel, nouveau)  # liste blanche

    # UPDATE dossier SET etat = :nouveau WHERE id = :id AND etat = :actuel;
    modifie = session.execute(
        update(Dossier)
        .where(Dossier.id == dossier_id, Dossier.etat == actuel)
        .values(etat=nouveau)
    )
    if modifie.rowcount == 0:
        dernier = session.scalars(
            select(Audit.acteur)
            .where(Audit.dossier_id == dossier_id)
            .order_by(Audit.id.desc())
        ).first()
        raise ConflictError(
            f"Le dossier {dossier_id} n'est pas à l'état {actuel}"
            f" (dernier acteur : {dernier or 'aucun'})."
        )

    session.add(
        Audit(
            dossier_id=dossier_id,
            de=actuel,
            vers=nouveau,
            acteur=acteur,
            motif=motif,
            version=version,
        )
    )
    session.flush()
    return nouveau
