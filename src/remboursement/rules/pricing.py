import hashlib
import tomllib
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

PRICING_FILE = Path(__file__).with_name("baremes.toml")


@dataclass(frozen=True)
class Reimbursement:
    amount: Decimal
    cap: Decimal
    version: str
    article: str
    reason: str | None
    pricing_hash: str


@dataclass(frozen=True)
class Pricing:
    versions: dict
    fingerprint: str


def load_pricing() -> Pricing:
    with PRICING_FILE.open("rb") as file:
        raw = file.read()
        return Pricing(
            versions=tomllib.loads(raw.decode("utf-8")),
            fingerprint=hashlib.sha256(raw).hexdigest(),
        )


def find_version(pricing: Pricing, care_date: date) -> str:
    versions = pricing.versions
    versions = sorted(
        versions.items(),
        key=lambda item: item[1]["debut"],
        reverse=True,
    )

    for version_name, info in versions:
        if care_date >= info["debut"]:
            return version_name

    raise ValueError(f"Aucun barème trouvé pour le {care_date}")


def compute_reimbursement(
    pricing: Pricing, plan: str, care_date: date, session_fee: Decimal
) -> Reimbursement:
    pricing_hash = pricing.fingerprint
    versions = pricing.versions
    version = find_version(pricing, care_date)

    cap = Decimal(versions[version][plan]["plafond"])
    article = versions[version]["article_plafond"]
    if cap < session_fee:
        amount = cap
        reason = "Plafond atteint"
    else:
        amount = session_fee
        reason = None
    return Reimbursement(
        amount=amount,
        cap=cap,
        version=version,
        article=article,
        reason=reason,
        pricing_hash=pricing_hash,
    )
