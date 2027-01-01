"""Tests de l'API : base de test, extraction remplacée, aucun appel au modèle."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_validation import JUSTIFICATIF, SOURCE, ajouter_praticien, instruire

from remboursement.api import app as api
from remboursement.checks.models import Praticien
from remboursement.extraction.extract import ExtractionError
from remboursement.workflow import pipeline
from remboursement.workflow.validation import Utilisateur

PDF = SOURCE.read_bytes()
GESTIONNAIRE = {"Authorization": "Bearer jeton-g001"}
# Texte lu par les contrôles : il doit correspondre à JUSTIFICATIF.
TEXTE = """Facture de soins (document fictif)
Praticien : Praticien Unique
Patient : Lina Carpentier (adhérent T001)
Date des soins : 11/12/2026
Prestation : séance d'ostéopathie
Frais de séance : 50,00 €
Frais annexes : 0,00 €
Total payé : 50,00 € (cinquante euros)"""


@pytest.fixture
def client(session, monkeypatch, tmp_path):
    monkeypatch.setenv("REMB_JETONS", "G001:jeton-g001,L001:jeton-l001")
    monkeypatch.setattr(api, "DEPOT", tmp_path)
    monkeypatch.setattr(pipeline, "read_text", lambda path: TEXTE)
    session.add_all(
        [
            Utilisateur(id="G001", nom="Alice", role="gestionnaire"),
            Utilisateur(id="L001", nom="Lecteur", role="lecteur"),
        ]
    )
    ajouter_praticien(session)

    def session_de_test():
        # Même transaction que le test : tout est annulé à la fin.
        with Session(
            bind=session.connection(), join_transaction_mode="create_savepoint"
        ) as autre:
            yield autre

    api.app.dependency_overrides[api.get_session] = session_de_test
    api.app.dependency_overrides[api.get_extracteur] = lambda: lambda _: JUSTIFICATIF
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def deposer(client, dossier_id="D-901"):
    return client.post(
        "/dossiers",
        data={"dossier_id": dossier_id},
        files={"fichier": ("facture.pdf", PDF, "application/pdf")},
    )


def valider(client, entetes=GESTIONNAIRE, numero=1):
    corps = {"decision": "VALIDE", "numero": numero}
    return client.post("/dossiers/D-901/decision", json=corps, headers=entetes)


def test_depot_puis_lecture(client):
    reponse = deposer(client)

    assert reponse.status_code == 201
    assert reponse.json()["decision"] == "PROPOSER"
    assert client.get("/dossiers/D-901").json() == reponse.json()
    assert "D-901" in [d["id"] for d in client.get("/dossiers").json()]


def test_dossier_inconnu(client):
    assert client.get("/dossiers/D-999").status_code == 404


def test_identifiant_refuse(client):
    assert deposer(client, "../x").status_code == 422


def test_depot_en_double(client, tmp_path):
    deposer(client)

    assert deposer(client).status_code == 409
    assert (tmp_path / "D-901.pdf").read_bytes() == PDF


def test_decision_sans_jeton(client):
    deposer(client)

    assert valider(client, entetes={}).status_code == 401
    assert valider(client, {"Authorization": "Bearer faux"}).status_code == 401
    assert client.get("/dossiers/D-901").json()["etat"] == "A_VALIDER"


def test_decision_non_habilitee(client):
    deposer(client)

    reponse = valider(client, {"Authorization": "Bearer jeton-l001"})

    assert reponse.status_code == 403


def test_validation_puis_rejeu(client):
    deposer(client)

    assert valider(client).json()["etat"] == "VALIDE"
    assert valider(client).status_code == 409


def test_proposition_perimee(client):
    deposer(client)

    assert valider(client, numero=2).status_code == 409


def test_motif_obligatoire(client):
    deposer(client)

    corps = {"decision": "REJETE", "numero": 1}
    reponse = client.post("/dossiers/D-901/decision", json=corps, headers=GESTIONNAIRE)

    assert reponse.status_code == 422


def extraction_en_echec(categorie, service_indisponible=False):
    def extraire(path):
        raise ExtractionError(categorie, "échec", service_indisponible)

    api.app.dependency_overrides[api.get_extracteur] = lambda: extraire


def test_modele_en_panne_rien_n_est_enregistre(client, tmp_path):
    extraction_en_echec("ERREUR_INFERENCE", service_indisponible=True)

    assert deposer(client).status_code == 503
    assert client.get("/dossiers/D-901").status_code == 404
    assert not (tmp_path / "D-901.pdf").exists()

    api.app.dependency_overrides[api.get_extracteur] = lambda: lambda _: JUSTIFICATIF
    assert deposer(client).status_code == 201


@pytest.mark.parametrize("categorie", ["ILLISIBLE", "ERREUR_INFERENCE"])
def test_facture_inexploitable_mene_a_abstention(client, categorie):
    extraction_en_echec(categorie)

    reponse = deposer(client)

    assert reponse.status_code == 201
    assert reponse.json()["etat"] == "ABSTENTION"


def test_dossier_deja_connu_fichier_supprime(client, session, tmp_path):
    instruire(session, "D-901")

    assert deposer(client).status_code == 409
    assert not (tmp_path / "D-901.pdf").exists()


def test_validation_refusee_laisse_le_dossier_a_valider(client):
    deposer(client)
    deposer(client, "D-902")
    valider(client)

    corps = {"decision": "VALIDE", "numero": 1}
    reponse = client.post("/dossiers/D-902/decision", json=corps, headers=GESTIONNAIRE)

    assert reponse.status_code == 422
    detail = client.get("/dossiers/D-902").json()
    assert detail["etat"] == "A_VALIDER"
    assert detail["montant_si_validation"] is None
    assert "périmée" in detail["blocage"]


def test_montants_d_un_refus_visibles_avant_et_apres(client, session):
    session.get(Praticien, "T903").agree = False
    session.flush()

    avant = deposer(client).json()
    corps = {"decision": "VALIDE", "numero": 1, "motif": "agrément reçu"}
    apres = client.post(
        "/dossiers/D-901/decision", json=corps, headers=GESTIONNAIRE
    ).json()

    assert (avant["montant_si_validation"], avant["montant_paye"]) == ("45.00", None)
    assert apres["montant_paye"] == "45.00"
