"""Décision du gestionnaire et paiement simulé.

Rien ici ne fait de `commit` : l'appelant enregistre tout ou rien.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from remboursement.checks.eligibility import evaluer
from remboursement.checks.models import Adherent, Base, Remboursement
from remboursement.checks.referential import trouver_praticien
from remboursement.rules.pricing import Pricing, compute_reimbursement
from remboursement.workflow.enregistrement import Proposition
from remboursement.workflow.journal import ConflictError, Dossier, transition
from remboursement.workflow.states import EtatDossier

DECISIONS = (
    EtatDossier.VALIDE,
    EtatDossier.REJETE,
    EtatDossier.CLOTURE_SANS_SUITE,
)


class Utilisateur(Base):
    __tablename__ = "utilisateur"
    id: Mapped[str] = mapped_column(primary_key=True)
    nom: Mapped[str]
    role: Mapped[str]


class Validation(Base):
    __tablename__ = "validation"
    id: Mapped[int] = mapped_column(primary_key=True)
    dossier_id: Mapped[str] = mapped_column(ForeignKey("dossier.id"))
    proposition_id: Mapped[int] = mapped_column(ForeignKey("proposition.id"))
    decision: Mapped[str]
    acteur: Mapped[str] = mapped_column(ForeignKey("utilisateur.id"))
    motif: Mapped[str | None]
    montant: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    quand: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Paiement(Base):
    __tablename__ = "paiement"
    dossier_id: Mapped[str] = mapped_column(ForeignKey("dossier.id"), primary_key=True)
    validation_id: Mapped[int] = mapped_column(ForeignKey("validation.id"))
    montant: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    quand: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class DecisionError(Exception):
    """La décision demandée n'est pas possible."""


class HabilitationError(DecisionError):
    """L'acteur n'a pas le droit de décider."""


def derniere_proposition(session: Session, dossier_id: str) -> Proposition | None:
    requete = (
        select(Proposition)
        .where(Proposition.dossier_id == dossier_id)
        .order_by(Proposition.numero.desc())
    )
    return session.scalars(requete).first()


def montant_a_payer(
    session: Session, pricing: Pricing, proposition: Proposition
) -> Decimal:
    """Montant calculé par le code, jamais saisi."""
    valeurs = proposition.valeurs
    adherent = session.get(Adherent, valeurs["adherent_id"])
    date_soins = date.fromisoformat(valeurs["date_soins"])

    if proposition.decision == "PROPOSER":
        # L'historique a pu changer depuis l'instruction : on revérifie.
        actuelle = evaluer(
            session,
            pricing,
            adherent.id,
            trouver_praticien(session, valeurs["praticien_nom"]),
            valeurs["prestation"],
            date_soins,
        )
        if actuelle.statut != "PROPOSER":
            raise DecisionError(f"Proposition périmée : {actuelle.motif}.")
        return proposition.montant

    # Paiement malgré un refus : montant du barème présenté au gestionnaire.
    if pricing.fingerprint != proposition.empreinte_bareme:
        raise DecisionError("Le barème a changé depuis l'instruction.")
    frais = Decimal(valeurs["frais_seance"])
    return compute_reimbursement(pricing, adherent.formule, date_soins, frais).amount


def verrouiller_adherent(session: Session, adherent_id: str) -> None:
    """Fait passer une à une les validations d'un même adhérent.

    Le verrou tombe à la fin de la transaction. La suivante relit alors un historique
    à jour (maximum annuel, doublons). Verrou consultatif : aucun droit en plus.
    """
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext(adherent_id))))


def payer(session: Session, dossier_id: str) -> Paiement:
    """Paie un dossier validé. La rejouer rend le même paiement."""
    validation = session.scalars(
        select(Validation).where(Validation.dossier_id == dossier_id)
    ).first()
    if validation is None or validation.decision != EtatDossier.VALIDE:
        raise DecisionError(f"Aucune validation pour le dossier {dossier_id}.")

    nouveau = session.execute(
        insert(Paiement)
        .values(
            dossier_id=dossier_id,
            validation_id=validation.id,
            montant=validation.montant,
        )
        .on_conflict_do_nothing(index_elements=["dossier_id"])
        .returning(Paiement.dossier_id)
    ).scalar_one_or_none()

    if nouveau is not None:
        # L'historique sert ensuite à détecter les doublons et le maximum annuel.
        valeurs = session.get(Proposition, validation.proposition_id).valeurs
        session.add(
            Remboursement(
                id=dossier_id,
                adherent_id=valeurs["adherent_id"],
                praticien_id=trouver_praticien(session, valeurs["praticien_nom"]),
                prestation=valeurs["prestation"],
                date_soins=date.fromisoformat(valeurs["date_soins"]),
                montant_facture=Decimal(valeurs["frais_seance"]),
                montant_rembourse=validation.montant,
            )
        )
        try:
            session.flush()
        except IntegrityError as error:
            raise DecisionError("Cette séance est déjà remboursée.") from error

    return session.get(Paiement, dossier_id)


def decider(
    session: Session,
    pricing: Pricing,
    dossier_id: str,
    decision: EtatDossier,
    acteur: str,
    numero: int,
    motif: str | None = None,
) -> Validation:
    """Enregistre la décision d'un gestionnaire ; `VALIDE` déclenche le paiement.

    `numero` désigne la proposition que le gestionnaire a lue.
    """
    utilisateur = session.get(Utilisateur, acteur)
    if utilisateur is None or utilisateur.role != "gestionnaire":
        raise HabilitationError(f"{acteur} n'est pas un gestionnaire.")
    if decision not in DECISIONS:
        raise DecisionError(f"{decision} n'est pas une décision.")

    actuel = session.scalar(select(Dossier.etat).where(Dossier.id == dossier_id))
    if actuel is None:
        raise DecisionError(f"Dossier inconnu : {dossier_id}.")
    deja = session.scalar(
        select(Validation.acteur).where(Validation.dossier_id == dossier_id)
    )
    if deja is not None:
        raise ConflictError(f"Le dossier {dossier_id} est déjà traité par {deja}.")

    proposition = derniere_proposition(session, dossier_id)
    if proposition.numero != numero:
        raise ConflictError(f"La proposition {numero} n'est plus la dernière.")

    motif = (motif or "").strip() or None
    suit_la_proposition = (
        decision == EtatDossier.VALIDE and proposition.decision == "PROPOSER"
    )
    if motif is None and not suit_la_proposition:
        raise DecisionError("Un motif est obligatoire pour cette décision.")

    adherent_id = proposition.valeurs.get("adherent_id")
    if decision == EtatDossier.VALIDE and adherent_id:
        verrouiller_adherent(session, adherent_id)

    # La liste blanche n'autorise VALIDE que depuis A_VALIDER.
    transition(
        session,
        dossier_id,
        EtatDossier(actuel),
        decision,
        acteur,
        motif,
        str(numero),
    )

    montant = None
    if decision == EtatDossier.VALIDE:
        montant = montant_a_payer(session, pricing, proposition)
        if montant <= 0:
            raise DecisionError("Rien à payer sur ce dossier.")

    validation = Validation(
        dossier_id=dossier_id,
        proposition_id=proposition.id,
        decision=decision,
        acteur=acteur,
        motif=motif,
        montant=montant,
    )
    session.add(validation)
    session.flush()

    if decision == EtatDossier.VALIDE:
        payer(session, dossier_id)
    return validation
