from pydantic import BaseModel


class FakeProvider:
    def __init__(self, response: dict):
        self.response = response

    def generate[T: BaseModel](
        self, instructions: str, data: str, schema: type[T]
    ) -> T:
        return schema.model_validate(self.response)
