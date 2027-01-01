import os
from collections.abc import Callable
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import URL, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from remboursement.api.auth import get_acteur
from remboursement.workflow.instruction import (
    Justificatif,
    ModeleIndisponibleError,
    decider_dossier,
    exiger_le_modele,
    extraire_local,
    instruire_dossier,
    montant_annonce,
)
from remboursement.workflow.journal import ConflictError, Dossier
from remboursement.workflow.states import EtatDossier
from remboursement.workflow.validation import (
    DecisionError,
    HabilitationError,
    Paiement,
    derniere_proposition,
)

app = FastAPI(title="Assistant de remboursement")

DEPOT = Path("data/depots")  # relatif à la racine du projet

# Erreurs métier traduites à un seul endroit ; la plus précise l'emporte.
CODES = {
    HabilitationError: 403,
    ConflictError: 409,
    DecisionError: 422,
    ModeleIndisponibleError: 503,
}


def repondre_erreur(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=CODES[type(error)], content={"detail": str(error)})


for erreur in CODES:
    app.add_exception_handler(erreur, repondre_erreur)


@lru_cache
def get_engine():
    url = URL.create(
        "postgresql+psycopg",
        username="app",
        password=os.environ["DB_DEV_APP_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=5432,
        database="remb_dev",
    )
    return create_engine(url)


def get_session():
    with Session(get_engine()) as session:
        yield session


def get_extracteur() -> Callable[[Path], Justificatif]:
    return extraire_local


SessionDep = Annotated[Session, Depends(get_session)]


class DossierResume(BaseModel):
    id: str
    etat: str


@app.get("/dossiers")
def lister_dossiers(session: SessionDep) -> list[DossierResume]:
    dossiers = session.scalars(select(Dossier).order_by(Dossier.id))
    return [DossierResume(id=d.id, etat=d.etat) for d in dossiers]


class DossierDetail(DossierResume):
    numero: int
    decision: str | None
    montant: Decimal | None
    motif: str | None
    anomalies: list[str]
    valeurs: dict
    article: str | None
    citation: str | None
    montant_si_validation: Decimal | None  # ce que « Valider » paierait
    montant_paye: Decimal | None
    blocage: str | None  # pourquoi la validation serait refusée


@app.get("/dossiers/{dossier_id}")
def voir_dossier(dossier_id: str, session: SessionDep) -> DossierDetail:
    dossier = session.get(Dossier, dossier_id)
    if dossier is None:
        raise HTTPException(status_code=404, detail="Dossier inconnu")
    p = derniere_proposition(session, dossier_id)
    a_payer, blocage = None, None
    if dossier.etat == EtatDossier.A_VALIDER:
        a_payer, blocage = montant_annonce(session, p)
    paiement = session.get(Paiement, dossier_id)
    return DossierDetail(
        id=dossier.id,
        etat=dossier.etat,
        numero=p.numero,
        decision=p.decision,
        montant=p.montant,
        motif=p.motif,
        anomalies=p.anomalies,
        valeurs=p.valeurs,
        article=p.article,
        citation=p.citation,
        montant_si_validation=a_payer,
        montant_paye=paiement.montant if paiement else None,
        blocage=blocage,
    )


@app.post("/dossiers", status_code=201)
def creer(
    dossier_id: Annotated[str, Form(pattern=r"^D-\d{3}$")],
    fichier: Annotated[UploadFile, File()],
    session: SessionDep,
    extraire: Annotated[Callable[[Path], Justificatif], Depends(get_extracteur)],
) -> DossierDetail:
    DEPOT.mkdir(parents=True, exist_ok=True)
    chemin = DEPOT / f"{dossier_id}.pdf"
    try:
        with chemin.open("xb") as depot:  # « x » : refuse d'écraser un fichier
            depot.write(fichier.file.read())
    except FileExistsError as error:
        raise HTTPException(status_code=409, detail="Dossier déjà déposé") from error

    enregistre = False
    try:
        with session.begin():  # tout est écrit, ou rien
            instruire_dossier(session, dossier_id, chemin, exiger_le_modele(extraire))
        enregistre = True
    except IntegrityError as error:
        raise HTTPException(status_code=409, detail="Dossier déjà connu") from error
    finally:
        if not enregistre:
            chemin.unlink()

    return voir_dossier(dossier_id, session)


class DecisionDemande(BaseModel):
    decision: EtatDossier
    numero: int  # la proposition que le gestionnaire a lue
    motif: str | None = None


@app.post("/dossiers/{dossier_id}/decision")
def decider_un_dossier(
    dossier_id: str,
    demande: DecisionDemande,
    acteur: Annotated[str, Depends(get_acteur)],
    session: SessionDep,
) -> DossierDetail:
    with session.begin():  # décision, paiement et journal ensemble
        decider_dossier(
            session,
            dossier_id,
            demande.decision,
            acteur,
            demande.numero,
            demande.motif,
        )
    return voir_dossier(dossier_id, session)
