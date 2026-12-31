from typing import Protocol

from pydantic import BaseModel


class Provider(Protocol):
    def generate[T: BaseModel](
        self, instructions: str, data: str, schema: type[T]
    ) -> T: ...
