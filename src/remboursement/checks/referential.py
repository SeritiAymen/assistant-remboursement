import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from remboursement.checks.models import Adherent, Praticien


def trouver_praticien(session: Session, nom: str) -> str | None:
    """Identifiant du praticien portant ce nom ; None s'il y en a zéro ou plusieurs."""
    # SELECT id FROM praticien WHERE nom = :nom;
    requete = select(Praticien.id).where(Praticien.nom == nom)
    identifiants = session.scalars(requete).all()

    if len(identifiants) != 1:
        return None
    return identifiants[0]


def _comparable(nom: str) -> str:
    """Ignore la casse, les espaces en trop et le codage des accents, rien d'autre."""
    return " ".join(unicodedata.normalize("NFC", nom).casefold().split())


def trouver_adherent(
    session: Session, nom: str, numero: str | None
) -> tuple[str | None, str | None]:
    """Rend (identifiant, None), ou (None, raison) si l'adhérent reste incertain.

    Le numéro figure rarement sur une facture : le nom doit alors désigner un seul
    adhérent. S'il y figure, il doit désigner un adhérent de ce nom.
    """
    # La comparaison se fait ici : suffisant pour 100 adhérents, pas pour des millions.
    homonymes = [
        identifiant
        for identifiant, autre in session.execute(select(Adherent.id, Adherent.nom))
        if _comparable(autre) == _comparable(nom)
    ]
    if numero:
        if numero in homonymes:
            return numero, None
        return None, "le numéro d'adhérent ne correspond pas au nom"
    if not homonymes:
        return None, "aucun adhérent à ce nom"
    if len(homonymes) > 1:
        return None, "plusieurs adhérents portent ce nom"
    return homonymes[0], None
