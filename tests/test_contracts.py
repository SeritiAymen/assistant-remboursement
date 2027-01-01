import pytest

from remboursement.rules.contracts import decouper_par_article


def test_decoupage_normal():
    text = "Article 1. Objet\nAAA\nArticle 2. Prestations\nBBB\nArticle 3. Règles\narticle 4"
    attendu = {"1": "Objet\nAAA", "2": "Prestations\nBBB", "3": "Règles\narticle 4"}
    assert decouper_par_article(text) == attendu


def test_numero_double():
    text = "Article 1. Objet\nAAA\nArticle 2. Prestations\nBBB\nArticle 2. Règles\narticle 4"

    with pytest.raises(ValueError):
        decouper_par_article(text)
