"""Historique des remboursements : séances comptées et doublons."""

from datetime import date

from remboursement.checks.history import chercher_doublon, compter_seances


def test_compte_une_seance_de_la_meme_annee(session, ajouter_remboursement):
    ajouter_remboursement(date(2026, 3, 10))

    assert compter_seances(session, "T001", date(2026, 6, 1)) == 1


def test_compte_une_seance_fin_annee(session, ajouter_remboursement):
    ajouter_remboursement(date(2026, 12, 31))

    assert compter_seances(session, "T001", date(2026, 6, 1)) == 1


def test_compte_une_seance_limite_annee(session, ajouter_remboursement):
    ajouter_remboursement(date(2025, 12, 31))

    assert compter_seances(session, "T001", date(2026, 6, 1)) == 0


def test_chercher_doublon_none(session, ajouter_remboursement):
    ajouter_remboursement(date(2026, 3, 10))

    assert (
        chercher_doublon(session, "T001", "osteopathie", date(2025, 2, 18), "T901")
        is None
    )


def test_chercher_doublon_confirme(session, ajouter_remboursement):
    ajouter_remboursement(date(2026, 3, 10))

    assert (
        chercher_doublon(session, "T001", "osteopathie", date(2026, 3, 10), "T901")
        == "confirme"
    )


def test_chercher_doublon_suspect(session, ajouter_remboursement):
    ajouter_remboursement(date(2026, 3, 10))

    assert (
        chercher_doublon(session, "T001", "osteopathie", date(2026, 3, 10), "T902")
        == "suspect"
    )
