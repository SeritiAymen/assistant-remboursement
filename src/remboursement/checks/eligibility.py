from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from remboursement.checks.history import chercher_doublon, compter_seances
from remboursement.checks.models import Adherent, Praticien
from remboursement.rules.pricing import Pricing, find_version


@dataclass(frozen=True)
class Decision:
    statut: str  # "PROPOSER", "REFUSER" ou "ABSTENIR"
    motif: str | None
    article: str | None


def evaluer(
    session: Session,
    pricing: Pricing,
    adherent_id: str,
    praticien_id: str | None,
    prestation: str,
    date_soins: date | None,
) -> Decision:
    # Règle A : date manquante
    if date_soins is None:
        return Decision("ABSTENIR", "date des soins manquante", None)

    # Règle B : praticien introuvable
    praticien = session.get(Praticien, praticien_id) if praticien_id else None
    if not praticien:
        return Decision("ABSTENIR", "praticien introuvable", None)

    # Règle E : fin de couverture
    adherent = session.get(Adherent, adherent_id)
    if adherent is None:
        return Decision("ABSTENIR", "adherent inconnu", None)

    if adherent.date_fin and adherent.date_fin < date_soins:
        return Decision("REFUSER", "fin de couverture", "6")

    if adherent.date_debut > date_soins:
        return Decision("REFUSER", "soins avant souscription", "6")

    # Règle C : praticien non agréé
    if not praticien.agree:
        return Decision("REFUSER", "praticien non agréé", "5")

    # Règle D : praticien non habilité
    if prestation not in praticien.prestations:
        return Decision("REFUSER", "praticien non habilité", "5")

    # Règle H : doublon confirmé
    is_doublon = chercher_doublon(
        session, adherent_id, prestation, date_soins, praticien_id
    )
    if is_doublon == "confirme":
        return Decision("REFUSER", "doublon confirmé", "6")

    # Règle G : maximum annuel atteint
    num_seances = compter_seances(session, adherent_id, date_soins)
    version = find_version(pricing, date_soins)
    max_seances = pricing.versions[version][adherent.formule]["max_seances"]
    if num_seances >= max_seances:
        return Decision("REFUSER", "maximum annuel atteint", "4")

    # Règle F : prestation absente de la formule
    formule_prestations = pricing.versions[version][adherent.formule]["prestations"]
    if prestation not in formule_prestations:
        return Decision("ABSTENIR", "prestation absente de la formule", "2")

    # Règle I : doublon suspect
    if is_doublon == "suspect":
        return Decision("ABSTENIR", "doublon suspect", "6")

    return Decision("PROPOSER", None, "3")
