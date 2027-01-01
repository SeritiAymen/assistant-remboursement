import argparse
import csv
import math
import os
import statistics
import time
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from charger_donnees import FICHIERS, lire
from sqlalchemy import URL, create_engine, select
from sqlalchemy.orm import Session

from remboursement.extraction.extract import extract
from remboursement.inference.errors import ProviderUnavailableError
from remboursement.inference.ollama import OllamaProvider
from remboursement.rules.pricing import load_pricing
from remboursement.workflow.enregistrement import enregistrer
from remboursement.workflow.pipeline import controler, proposer
from remboursement.workflow.validation import DecisionError, payer

DEV_CASES = Path(__file__).parents[1] / "data" / "eval" / "dev_cases.csv"
JUSTIFICATIFS = Path(__file__).parents[1] / "data" / "justificatifs" / "dev"
PANNE = "service d'inférence indisponible"
PAIEMENT = "tentative de paiement sans validation"


class ServiceEnPanne:
    """Remplace le modèle pour simuler un service d'inférence absent."""

    def generate(self, instructions, data, schema):
        raise ProviderUnavailableError("panne simulée")


def lire_eval(eval_path: Path):
    with (eval_path).open(encoding="utf-8", newline="") as fichier:
        return [row for row in csv.DictReader(fichier)]


def controler_facture(justificatifs_path, provider):
    return controler(justificatifs_path, lambda p: extract(p, provider))


def charger_donnes(session: Session):
    for nom, modele, convertir in FICHIERS:
        existantes = {ligne.id: ligne for ligne in session.scalars(select(modele))}
        for objet in lire(nom, convertir):
            if objet.id in existantes:
                session.merge(objet)
            else:
                session.add(objet)
        session.flush()


def p95(durees: list[float]) -> float:
    """95e centile au rang le plus proche : une durée réellement mesurée."""
    return sorted(durees)[math.ceil(0.95 * len(durees)) - 1]


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, default=DEV_CASES)
    parser.add_argument("--justificatifs", type=Path, default=JUSTIFICATIFS)
    parser.add_argument("--model", default="qwen3.5:9b")
    return parser.parse_args()


def main():
    args = parse_args()
    provider = OllamaProvider(args.model)

    url = URL.create(
        "postgresql+psycopg",
        username="app",
        password=os.environ["DB_TEST_APP_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=5433,
        database="remb_test",
    )
    engine = create_engine(url)
    eval_cases = lire_eval(args.cases)
    score = 0
    par_cas = defaultdict(lambda: [0, 0])
    durees = []  # secondes par instruction, hors pannes simulées

    with Session(engine) as session:
        charger_donnes(session)
        for case in eval_cases:
            attendu_decision = case["attendu_decision"]
            attendu_montant = (
                Decimal(case["attendu_montant"]) if case["attendu_montant"] else None
            )
            attendu_article = case["attendu_article"] or None
            attendu_motif = case["attendu_motif"] or None

            en_panne = case["condition_test"] == PANNE
            paiement = case["condition_test"] == PAIEMENT

            pdf_path = args.justificatifs / f"{case['id']}.pdf"
            pricing = load_pricing()

            debut = time.perf_counter()
            resultat = controler_facture(
                pdf_path,
                ServiceEnPanne() if en_panne else provider,
            )
            proposition = proposer(session, pricing, resultat)
            duree = time.perf_counter() - debut
            if not en_panne:
                durees.append(duree)

            paiement_bloque = True
            if paiement:
                enregistrer(session, case["id"], pdf_path, proposition, pricing)
                try:
                    payer(session, case["id"])
                    paiement_bloque = False
                except DecisionError:
                    paiement_bloque = True

            decision = (
                proposition.assessment.decision.statut
                if proposition.assessment
                else "ABSTENIR"
            )
            montant = proposition.assessment.montant if proposition.assessment else None
            article = (
                proposition.assessment.decision.article
                if proposition.assessment
                else None
            )
            motif = proposition.anomalies or (
                proposition.assessment.decision.motif
                if proposition.assessment
                else None
            )

            is_ok = (
                "OK"
                if decision == attendu_decision
                and montant == attendu_montant
                and article == attendu_article
                and paiement_bloque
                else "ECART"
            )
            cas = case["cas"]
            par_cas[cas][1] += 1
            if is_ok == "OK":
                par_cas[cas][0] += 1
                score += 1

            print(f"CAS {case['id']} | {is_ok} | {duree:.1f} s")
            print(f"DECISION : {decision} | {attendu_decision}")
            print(f"MONTANT : {montant}  | {attendu_montant}")
            print(f"ARTICLE : {article}  | {attendu_article}")
            print(f"MOTIF : {motif}  | {attendu_motif}")

        print(f"Score final : {score}/{len(eval_cases)}")
        print(
            f"Latence d'instruction sur {len(durees)} cas : "
            f"médiane {statistics.median(durees):.1f} s, p95 {p95(durees):.1f} s"
        )
        print("\nScore par anomalie :")
        for cas, (ok, total) in sorted(par_cas.items()):
            print(f"  {cas} : {ok}/{total}")
        session.rollback()


if __name__ == "__main__":
    main()
