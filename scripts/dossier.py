"""Traite un dossier en ligne de commande, sur la base de développement.

    uv run --env-file .env python scripts/dossier.py ajouter-gestionnaire G001 "Nom"
    uv run --env-file .env python scripts/dossier.py instruire D-001 facture.pdf
    uv run --env-file .env python scripts/dossier.py voir D-001
    uv run --env-file .env python scripts/dossier.py decider D-001 VALIDE \\
        --acteur G001 --proposition 1

L'identité passée par --acteur n'est pas authentifiée : voir le README.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from sqlalchemy import URL, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from remboursement.rules.pricing import load_pricing
from remboursement.workflow.instruction import MODELE, extraire_local
from remboursement.workflow.instruction import instruire_dossier as instruire
from remboursement.workflow.journal import Audit, ConflictError, Dossier
from remboursement.workflow.states import EtatDossier
from remboursement.workflow.validation import (
    DECISIONS,
    DecisionError,
    Paiement,
    Utilisateur,
    decider,
    derniere_proposition,
)


def voir(session, dossier_id) -> str:
    dossier = session.get(Dossier, dossier_id)
    if dossier is None:
        raise DecisionError(f"Dossier inconnu : {dossier_id}.")
    p = derniere_proposition(session, dossier_id)
    lignes = [
        f"Dossier {dossier_id} : {dossier.etat}",
        f"Proposition {p.numero} : {p.decision or 'aucune'}  montant : {p.montant}",
        f"Motif : {p.motif or '-'}  anomalies : {', '.join(p.anomalies) or '-'}",
        f"Source : {p.source}  (SHA-256 {p.source_empreinte[:12]})",
        f"Barème : {p.version_bareme}  (SHA-256 {p.empreinte_bareme[:12]})",
        f"Valeurs extraites : {json.dumps(p.valeurs, ensure_ascii=False)}",
        f"Article {p.article or '-'} : {p.citation or '-'}",
        "Journal :",
    ]
    requete = select(Audit).where(Audit.dossier_id == dossier_id).order_by(Audit.id)
    lignes += [
        f"  {a.quand:%d/%m %H:%M}  {a.de} -> {a.vers}  par {a.acteur}"
        + (f"  ({a.motif})" if a.motif else "")
        for a in session.scalars(requete)
    ]
    paiement = session.get(Paiement, dossier_id)
    if paiement:
        lignes.append(f"Paiement simulé : {paiement.montant} €")
    return "\n".join(lignes)


def arguments():
    parser = argparse.ArgumentParser(description="Dossiers de remboursement")
    commandes = parser.add_subparsers(dest="commande", required=True)

    c = commandes.add_parser("ajouter-gestionnaire")
    c.add_argument("id")
    c.add_argument("nom")

    c = commandes.add_parser("instruire")
    c.add_argument("dossier")
    c.add_argument("pdf", type=Path)
    c.add_argument("--modele", default=MODELE)

    c = commandes.add_parser("voir")
    c.add_argument("dossier")

    c = commandes.add_parser("decider")
    c.add_argument("dossier")
    c.add_argument("decision", type=EtatDossier, choices=DECISIONS)
    c.add_argument("--acteur", required=True)
    c.add_argument("--proposition", type=int, required=True)
    c.add_argument("--motif")
    return parser.parse_args()


def main():
    args = arguments()
    url = URL.create(
        "postgresql+psycopg",
        username="app",
        password=os.environ["DB_DEV_APP_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=5432,
        database="remb_dev",
    )
    try:
        # `begin` : une seule transaction, annulée en entier à la moindre erreur
        with Session(create_engine(url)) as session, session.begin():
            if args.commande == "ajouter-gestionnaire":
                session.add(Utilisateur(id=args.id, nom=args.nom, role="gestionnaire"))
            elif args.commande == "instruire":
                instruire(
                    session,
                    args.dossier,
                    args.pdf,
                    lambda p: extraire_local(p, args.modele),
                )
            elif args.commande == "decider":
                decider(
                    session,
                    load_pricing(),
                    args.dossier,
                    args.decision,
                    args.acteur,
                    args.proposition,
                    args.motif,
                )
            if args.commande != "ajouter-gestionnaire":
                session.flush()
                print(voir(session, args.dossier))
    except (DecisionError, ConflictError, ValueError) as error:
        sys.exit(f"Refusé : {error}")
    except IntegrityError:
        sys.exit("Refusé : cet identifiant existe déjà.")


if __name__ == "__main__":
    main()
