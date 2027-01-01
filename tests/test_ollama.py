"""OllamaProvider sans réseau : `httpx.post` est remplacé dans chaque test."""

import json

import httpx
import pytest
from pydantic import BaseModel

from remboursement.inference.errors import (
    InvalidOutputError,
    ProviderUnavailableError,
    TemporaryError,
)
from remboursement.inference.ollama import OllamaProvider


class Answer(BaseModel):
    name: str


REQUEST = httpx.Request("POST", "http://localhost:11434/api/chat")


def replace_post(monkeypatch, outcome):
    """Le faux `post` lève `outcome` s'il est une erreur, sinon le renvoie."""
    calls = []

    def fake_post(url, **kwargs):
        calls.append(kwargs["json"])
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(httpx, "post", fake_post)
    return calls


def response(status=200, body=None):
    return httpx.Response(status, json=body, request=REQUEST)


def generate():
    return OllamaProvider("modele").generate("ordres", "facture", Answer)


def test_reponse_valide_et_requete_envoyee(monkeypatch):
    body = {"message": {"content": '{"name": "ok"}'}}
    calls = replace_post(monkeypatch, response(body=body))

    assert generate() == Answer(name="ok")

    system, user = calls[0]["messages"]
    assert system["content"].startswith("ordres")
    assert json.dumps(Answer.model_json_schema()) in system["content"]
    assert "facture" not in system["content"]
    assert user == {"role": "user", "content": "facture"}
    assert calls[0]["format"] == Answer.model_json_schema()


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        (httpx.ConnectError("éteint"), ProviderUnavailableError),
        (httpx.RemoteProtocolError("coupure"), ProviderUnavailableError),
        (httpx.ReadTimeout("lent"), TemporaryError),
        (response(404, {}), ProviderUnavailableError),
        (response(body={}), InvalidOutputError),
        (response(body={"message": {"content": "{}"}}), InvalidOutputError),
        (response(body={"message": {"content": "pas du JSON"}}), InvalidOutputError),
    ],
)
def test_les_pannes_deviennent_des_erreurs_typees(monkeypatch, outcome, expected):
    replace_post(monkeypatch, outcome)

    with pytest.raises(expected):
        generate()


@pytest.mark.parametrize(
    ("variable", "attendue"),
    [
        (None, "http://localhost:11434/api/chat"),
        ("http://ailleurs:11434", "http://ailleurs:11434/api/chat"),
    ],
)
def test_adresse_reglable(monkeypatch, variable, attendue):
    if variable is None:
        monkeypatch.delenv("REMB_OLLAMA", raising=False)
    else:
        monkeypatch.setenv("REMB_OLLAMA", variable)
    urls = []

    def fake_post(url, **kwargs):
        urls.append(url)
        return response(body={"message": {"content": '{"name": "ok"}'}})

    monkeypatch.setattr(httpx, "post", fake_post)
    generate()

    assert urls == [attendue]
