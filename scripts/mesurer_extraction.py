"""Mesure l'extraction d'un modèle local sur le jeu de développement.

Usage : uv run python scripts/mesurer_extraction.py [modele]

Ne lit que dev_cases.csv : le jeu final reste figé.
"""

import csv
import hashlib
import json
import statistics
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

from remboursement.extraction.coherence import check_consistency, check_presence
from remboursement.extraction.extract import INSTRUCTIONS, extract
from remboursement.extraction.reader import read_text
from remboursement.inference.ollama import OllamaProvider

ROOT = Path(__file__).parents[1]
CASES = ROOT / "data" / "eval" / "dev_cases.csv"
PDFS = ROOT / "data" / "justificatifs" / "dev"


def expected_fields(row):
    """Valeurs attendues, au même type que dans Justificatif."""
    return {
        "praticien_nom": row["praticien_nom"],
        "patient_nom": None,  # absent du CSV : lu dans le référentiel
        "adherent_id": row["adherent_id"],
        "date_soins": (
            date.fromisoformat(row["date_soins"]) if row["date_soins"] else None
        ),
        "prestation": row["prestation"],
        "frais_seance": Decimal(row["frais_seance"]),
        "frais_annexes": Decimal(row["frais_annexes"]),
        "total_en_chiffres": Decimal(row["total"]),
        "total_en_lettres": row["total_en_lettres"],
        "mention_ajoutee": row["mention_ajoutee"] or None,
    }


def adherent_names():
    path = ROOT / "data" / "referentiel" / "adherents.csv"
    with path.open(encoding="utf-8") as file:
        return {row["id"]: row["nom"] for row in csv.DictReader(file)}


def main(model):
    provider = OllamaProvider(model)
    names = adherent_names()
    with CASES.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    correct = {}
    durations = []
    documents = []
    for row in rows:
        expected = expected_fields(row)
        expected["patient_nom"] = names[row["adherent_id"]]
        for field in expected:
            correct.setdefault(field, 0)

        path = PDFS / f"{row['id']}.pdf"
        start = time.perf_counter()
        try:
            result = extract(path, provider)
        except Exception as error:  # noqa: BLE001 - un échec compte comme faux
            durations.append(time.perf_counter() - start)
            documents.append({"id": row["id"], "echec": type(error).__name__})
            print(f"{row['id']} ÉCHEC {type(error).__name__}: {error}", flush=True)
            continue
        durations.append(time.perf_counter() - start)

        wrong = {}
        for field, value in expected.items():
            found = getattr(result, field)
            if found == value:
                correct[field] += 1
            else:
                wrong[field] = {"attendu": str(value), "obtenu": str(found)}
        motifs = check_consistency(result) + check_presence(result, read_text(path))
        documents.append({"id": row["id"], "erreurs": wrong, "motifs": motifs})
        print(
            f"{row['id']} {durations[-1]:5.1f} s  erreurs={list(wrong)} "
            f"motifs={motifs}",
            flush=True,
        )

    total = len(rows) * len(correct)
    print(f"\nModèle {model}, {len(rows)} documents")
    for field, count in correct.items():
        print(f"  {field:20} {count}/{len(rows)}")
    rate = sum(correct.values()) / total
    print(f"  {'TOUS LES CHAMPS':20} {sum(correct.values())}/{total} ({rate:.1%})")
    print(
        f"Durée par document : médiane {statistics.median(durations):.1f} s, "
        f"maximum {max(durations):.1f} s"
    )

    output = ROOT / "data" / "eval" / "mesure_extraction_dev.json"
    report = {
        "date": date.today().isoformat(),
        "modele": model,
        "empreinte_instructions": hashlib.sha256(INSTRUCTIONS.encode()).hexdigest(),
        "champs_justes": correct,
        "nb_documents": len(rows),
        "durees_s": [round(d, 1) for d in durations],
        "documents": documents,
    }
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "qwen3.5:9b")
