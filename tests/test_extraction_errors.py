from pathlib import Path

import pytest

from remboursement.extraction import extract as module_extract
from remboursement.extraction.extract import ESSAIS, ExtractionError, extract
from remboursement.inference.errors import (
    InvalidOutputError,
    ProviderUnavailableError,
    TemporaryError,
)
from remboursement.workflow.pipeline import controler
from remboursement.workflow.states import EtatDossier

PDF = Path("data/justificatifs/dev/D01.pdf")


class EnPanne:
    def __init__(self, erreur):
        self.erreur = erreur
        self.appels = 0

    def generate(self, instructions, data, schema):
        self.appels += 1
        raise self.erreur("panne")


@pytest.mark.parametrize(
    "erreur, appels, indisponible",
    [
        (TemporaryError, ESSAIS, True),
        (ProviderUnavailableError, 1, True),
        (InvalidOutputError, ESSAIS, False),
    ],
)
def test_nouveaux_essais_selon_l_erreur(erreur, appels, indisponible):
    provider = EnPanne(erreur)

    with pytest.raises(ExtractionError) as levee:
        extract(PDF, provider, pause=lambda _: None)

    assert provider.appels == appels
    assert levee.value.service_indisponible == indisponible


def test_panne_du_modele_mene_a_abstention():
    provider = EnPanne(ProviderUnavailableError)

    resultat = controler(PDF, lambda p: extract(p, provider))

    assert resultat.etat == EtatDossier.ABSTENTION
    assert resultat.justificatif is None
    assert resultat.anomalies == ["ERREUR_INFERENCE : panne"]


@pytest.mark.parametrize("erreur", [NotImplementedError, TypeError, DeprecationWarning])
def test_pdf_abime_illisible(monkeypatch, erreur):
    def echouer(path):
        raise erreur("objet PDF inattendu")

    monkeypatch.setattr(module_extract, "read_text", echouer)

    with pytest.raises(ExtractionError) as levee:
        extract(PDF, EnPanne(TemporaryError))

    assert levee.value.categorie == "ILLISIBLE"


def test_document_absent_illisible():
    with pytest.raises(ExtractionError) as erreur:
        extract(Path("absent.pdf"), EnPanne(TemporaryError))

    assert erreur.value.categorie == "ILLISIBLE"
