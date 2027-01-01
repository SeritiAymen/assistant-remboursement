"""Identifie le gestionnaire par un jeton secret.

`REMB_JETONS` associe chaque gestionnaire à son jeton : « G001:jeton,G002:jeton ».
"""

import os
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

lecture_jeton = HTTPBearer(auto_error=False)


def get_acteur(
    jeton: Annotated[HTTPAuthorizationCredentials | None, Depends(lecture_jeton)],
) -> str:
    if jeton is not None:
        for paire in os.environ.get("REMB_JETONS", "").split(","):
            acteur, _, attendu = paire.strip().partition(":")
            # comparaison à durée constante ; un jeton vide n'ouvre rien
            if attendu and secrets.compare_digest(
                jeton.credentials.encode(), attendu.encode()
            ):
                return acteur
    raise HTTPException(
        status_code=401,
        detail="Identification requise",
        headers={"WWW-Authenticate": "Bearer"},
    )
