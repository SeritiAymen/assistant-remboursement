import pytest
from pydantic import BaseModel, ValidationError

from remboursement.inference.fake import FakeProvider


class Answer(BaseModel):
    name: str
    age: int
    mail: str


def test_valid_response():
    response = {"name": "test", "age": 21, "mail": "test@test.com"}
    fake_provider = FakeProvider(response=response)

    assert fake_provider.generate("instructions", "data", Answer)


def test_incomplete_response():
    response = {"name": "test", "mail": "test@test.com"}

    fake_provider = FakeProvider(response=response)

    with pytest.raises(ValidationError, match="age"):
        fake_provider.generate("instructions", "data", Answer)
