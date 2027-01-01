from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from remboursement.checks.eligibility import Decision, evaluer
from remboursement.checks.models import Adherent
from remboursement.rules.pricing import Pricing, compute_reimbursement
from remboursement.workflow.citations import citer


@dataclass(frozen=True)
class Assessment:
    decision: Decision
    montant: Decimal | None
    citation: str | None


def instruire(
    session: Session,
    pricing: Pricing,
    adherent_id: str,
    praticien_id: str | None,
    prestation: str,
    date_soins: date | None,
    frais_seance: Decimal,
) -> Assessment:
    decision = evaluer(
        session, pricing, adherent_id, praticien_id, prestation, date_soins
    )
    adherent = session.get(Adherent, adherent_id)
    if adherent is None:
        formule = None
    else:
        formule = adherent.formule
    citation = citer(formule, date_soins, decision.article, pricing)
    if decision.statut == "PROPOSER":
        reimbursement = compute_reimbursement(
            pricing, adherent.formule, date_soins, frais_seance
        )
        nouvelle_decision = replace(decision, motif=reimbursement.reason)
        return Assessment(
            decision=nouvelle_decision, montant=reimbursement.amount, citation=citation
        )
    if decision.statut == "REFUSER":
        return Assessment(decision=decision, montant=Decimal(0), citation=citation)
    return Assessment(decision=decision, montant=None, citation=citation)
