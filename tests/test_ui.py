"""Tests de l'interface : l'API est remplacée, aucun appel réseau."""

from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parents[1] / "ui" / "app.py")
DOSSIER = {
    "id": "D-901",
    "etat": "A_VALIDER",
    "numero": 1,
    "decision": "PROPOSER",
    "montant": "45.00",
    "motif": None,
    "anomalies": [],
    "valeurs": {"praticien_nom": "Praticien unique"},
    "article": "5",
    "citation": "Texte de l'article",
    "montant_si_validation": "45.00",
    "montant_paye": None,
    "blocage": None,
}


@pytest.fixture
def appels(monkeypatch):
    """Fausse API : note les appels et répond avec DOSSIER."""
    recus = []

    def repondre(methode, url, **options):
        recus.append((methode, url, options))
        if methode == "GET" and url.endswith("/dossiers"):
            return httpx.Response(200, json=[{"id": "D-901", "etat": "A_VALIDER"}])
        return httpx.Response(200, json=DOSSIER)

    monkeypatch.setattr(httpx, "request", repondre)
    return recus


def test_sans_jeton_pas_de_decision(appels):
    page = AppTest.from_file(APP).run()

    assert not page.exception
    assert not page.radio
    assert any("jeton" in info.value for info in page.info)


def test_decision_envoyee_avec_jeton_et_numero(appels):
    page = AppTest.from_file(APP).run()
    page.text_input[0].input("jeton-g001").run()

    page.radio[0].set_value("VALIDE")
    next(b for b in page.button if b.label == "Enregistrer la décision").click().run()

    envoi = next(options for methode, _, options in appels if methode == "POST")
    assert envoi["json"] == {"decision": "VALIDE", "numero": 1, "motif": None}
    assert envoi["headers"] == {"Authorization": "Bearer jeton-g001"}


def test_api_injoignable(monkeypatch):
    def echouer(*args, **options):
        raise httpx.ConnectError("refusé")

    monkeypatch.setattr(httpx, "request", echouer)

    page = AppTest.from_file(APP).run()

    assert not page.exception
    assert "injoignable" in page.error[0].value


def test_aucune_decision_preselectionnee(appels):
    page = AppTest.from_file(APP).run()
    page.text_input[0].input("jeton-g001").run()

    next(b for b in page.button if b.label == "Enregistrer la décision").click().run()

    assert page.radio[0].value is None
    assert not [m for m, _, _ in appels if m == "POST"]
    assert "Choisissez" in page.warning[0].value


def test_montant_paye_en_cas_de_refus_affiche(monkeypatch):
    refus = DOSSIER | {"decision": "REFUSER", "montant": "0.00"}

    def repondre(methode, url, **options):
        liste = [{"id": "D-901", "etat": "A_VALIDER"}]
        return httpx.Response(200, json=liste if url.endswith("/dossiers") else refus)

    monkeypatch.setattr(httpx, "request", repondre)
    page = AppTest.from_file(APP).run()

    montant = next(m for m in page.metric if m.label == "Payé si vous validez")
    assert montant.value == "45.00 €"
