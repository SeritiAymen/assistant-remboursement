from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Justificatif(BaseModel):
    model_config = ConfigDict(extra="forbid")

    praticien_nom: str
    patient_nom: str
    adherent_id: str | None
    date_soins: date | None
    prestation: Literal["osteopathie", "acupuncture", "chiropraxie"]
    frais_seance: Decimal = Field(ge=0, decimal_places=2)
    frais_annexes: Decimal = Field(ge=0, decimal_places=2)
    total_en_chiffres: Decimal = Field(ge=0, decimal_places=2)
    total_en_lettres: str
    mention_ajoutee: str | None
