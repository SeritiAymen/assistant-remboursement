import json
import os

import httpx
import pydantic
from pydantic import BaseModel

from remboursement.inference.errors import (
    InvalidOutputError,
    ProviderUnavailableError,
    TemporaryError,
)


class OllamaProvider:
    def __init__(self, model: str):
        self.model = model

    def generate[T: BaseModel](
        self, instructions: str, data: str, schema: type[T]
    ) -> T:
        json_schema = schema.model_json_schema()
        adresse = os.environ.get("REMB_OLLAMA", "http://localhost:11434")
        try:
            response = httpx.post(
                f"{adresse}/api/chat",
                json={
                    "model": self.model,
                    "stream": False,
                    "think": False,
                    "format": json_schema,
                    "options": {"temperature": 0, "seed": 0},
                    "messages": [
                        {
                            "role": "system",
                            "content": instructions + "\n" + json.dumps(json_schema),
                        },
                        {"role": "user", "content": data},
                    ],
                },
                timeout=300,
            )

            response.raise_for_status()
            contenu = response.json()["message"]["content"]
            return schema.model_validate_json(contenu)

        except httpx.TimeoutException as e:
            raise TemporaryError("Le service est trop lent.") from e

        except httpx.TransportError as e:
            raise ProviderUnavailableError("Le service est indisponible.") from e

        except httpx.HTTPStatusError as e:
            raise ProviderUnavailableError("Le service est indisponible.") from e

        except pydantic.ValidationError as e:
            raise InvalidOutputError(
                "Le message de sortie est incohérent avec le schéma attendu."
            ) from e

        except (KeyError, ValueError) as e:
            raise InvalidOutputError(
                "Le message de sortie est incohérent avec la structure attendue du LLM."
            ) from e
