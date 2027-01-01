from datetime import date
from pathlib import Path

from remboursement.extraction.reader import read_text
from remboursement.rules.contracts import decouper_par_article
from remboursement.rules.pricing import Pricing, find_version

CONTRACTS_PATH = Path(__file__).parents[3] / "data" / "contracts"


def citer(
    formule: str | None, date_soins: date | None, article: str | None, pricing: Pricing
) -> str | None:
    if not (formule and date_soins and article):
        return None
    try:
        version = find_version(pricing, date_soins).lower()
    except ValueError:
        return None
    formule = formule.lower()
    text = read_text(CONTRACTS_PATH / f"{formule}_{version}.pdf")
    return decouper_par_article(text).get(article)
