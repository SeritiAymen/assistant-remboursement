from enum import StrEnum


class EtatDossier(StrEnum):
    RECU = "RECU"
    EXTRAIT = "EXTRAIT"
    CONTROLE = "CONTROLE"
    CALCULE = "CALCULE"
    A_VALIDER = "A_VALIDER"
    ABSTENTION = "ABSTENTION"
    VALIDE = "VALIDE"
    REJETE = "REJETE"
    CLOTURE_SANS_SUITE = "CLOTURE_SANS_SUITE"


PASSAGES = {
    EtatDossier.RECU: {EtatDossier.EXTRAIT, EtatDossier.ABSTENTION},
    EtatDossier.EXTRAIT: {EtatDossier.CONTROLE},
    EtatDossier.CONTROLE: {EtatDossier.CALCULE, EtatDossier.ABSTENTION},
    EtatDossier.CALCULE: {EtatDossier.A_VALIDER},
    EtatDossier.A_VALIDER: {
        EtatDossier.VALIDE,
        EtatDossier.REJETE,
        EtatDossier.CLOTURE_SANS_SUITE,
        EtatDossier.CONTROLE,
    },
    EtatDossier.ABSTENTION: {
        EtatDossier.CONTROLE,
        EtatDossier.REJETE,
        EtatDossier.CLOTURE_SANS_SUITE,
    },
}

ETATS_FINAUX = {EtatDossier.VALIDE, EtatDossier.REJETE, EtatDossier.CLOTURE_SANS_SUITE}


def changer_etat(actuel: EtatDossier, nouveau: EtatDossier) -> EtatDossier:
    if actuel in ETATS_FINAUX:
        raise ValueError("Le dossier est dans un état final.")
    if nouveau in PASSAGES[actuel]:
        return nouveau
    else:
        raise ValueError(
            f"Les transitions autorisées de {actuel} sont {PASSAGES[actuel]}"
        )
