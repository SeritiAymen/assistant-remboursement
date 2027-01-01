from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from remboursement.checks.models import Remboursement


def compter_seances(session: Session, adherent_id: str, date_soins: date) -> int:
    # SELECT COUNT(id)
    # FROM remboursement
    # WHERE adherent_id = :adherent_id
    # AND date_soins BETWEEN :debut AND :fin;

    year = date_soins.year
    debut = date(year, 1, 1)
    fin = date(year, 12, 31)

    requete = (
        select(func.count())
        .select_from(Remboursement)
        .where(
            Remboursement.adherent_id == adherent_id,
            Remboursement.date_soins.between(debut, fin),
        )
    )
    return session.execute(requete).scalar_one()


def chercher_doublon(
    session: Session,
    adherent_id: str,
    prestation: str,
    date_soins: date,
    praticien_id: str,
) -> str | None:
    # SELECT praticien_id
    # FROM remboursement
    # WHERE adherent_id = :adherent_id
    # AND prestation = :prestation
    # AND date_soins = :date_soins;

    requete = (
        select(Remboursement.praticien_id)
        .select_from(Remboursement)
        .where(
            Remboursement.prestation == prestation,
            Remboursement.adherent_id == adherent_id,
            Remboursement.date_soins == date_soins,
        )
    )

    praticiens = session.scalars(requete).all()

    if not praticiens:
        return None
    if praticien_id in praticiens:
        return "confirme"
    return "suspect"
