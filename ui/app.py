"""Interface du gestionnaire : elle appelle l'API, sans aucune règle métier."""

import os

import httpx
import streamlit as st

API = os.environ.get("REMB_API", "http://127.0.0.1:8000")
DELAI = 920  # secondes : une extraction peut demander trois appels au modèle
DECISIONS = ["VALIDE", "REJETE", "CLOTURE_SANS_SUITE"]


def appeler(methode: str, route: str, **options):
    """Appelle l'API ; affiche l'erreur et rend None en cas d'échec."""
    try:
        reponse = httpx.request(methode, f"{API}{route}", timeout=DELAI, **options)
    except httpx.HTTPError:
        st.error(f"API injoignable à l'adresse {API}.")
        return None
    if reponse.is_success:
        return reponse.json()
    try:
        detail = reponse.json()["detail"]
    except (ValueError, KeyError):
        detail = "erreur interne"
    if isinstance(detail, list):  # erreur de saisie détectée par FastAPI
        detail = " ; ".join(erreur["msg"] for erreur in detail)
    st.error(f"Refusé ({reponse.status_code}) : {detail}")
    return None


def ouvrir(dossier_id: str, message: str) -> None:
    """Recharge la page sur ce dossier, avec un message de succès."""
    st.session_state["a_ouvrir"] = dossier_id
    st.session_state["message"] = message
    st.rerun()


def formulaire_depot() -> None:
    with st.sidebar.form("depot"):
        st.subheader("Déposer un justificatif")
        dossier_id = st.text_input("Identifiant du dossier", placeholder="D-001")
        fichier = st.file_uploader("Facture (PDF)", type="pdf")
        envoye = st.form_submit_button("Instruire", type="primary")
    if not envoye:
        return
    if not dossier_id or fichier is None:
        st.sidebar.warning("Il faut un identifiant et un fichier.")
        return
    with st.spinner("Lecture du justificatif en cours…"):
        dossier = appeler(
            "POST",
            "/dossiers",
            data={"dossier_id": dossier_id},
            files={"fichier": (fichier.name, fichier.getvalue(), "application/pdf")},
        )
    if dossier:
        ouvrir(dossier["id"], f"Dossier {dossier['id']} instruit.")


def afficher(dossier: dict) -> None:
    # st.text et st.dataframe : le contenu d'un PDF n'est jamais interprété.
    st.subheader(f"Dossier {dossier['id']} : {dossier['etat']}")
    if dossier["decision"] == "ABSTENIR":
        st.warning("L'assistant s'abstient : à examiner par le gestionnaire.")
    colonnes = st.columns(2)
    colonnes[0].metric("Proposition", dossier["decision"] or "aucune")
    if dossier["montant_paye"]:
        libelle, montant = "Montant payé", dossier["montant_paye"]
    elif dossier["montant_si_validation"]:
        libelle, montant = "Payé si vous validez", dossier["montant_si_validation"]
    else:
        libelle, montant = "Montant calculé", dossier["montant"]
    colonnes[1].metric(libelle, f"{montant} €" if montant else "aucun")
    if dossier["blocage"]:
        st.warning(f"Validation impossible : {dossier['blocage']}")
    if dossier["motif"]:
        st.text(f"Motif : {dossier['motif']}")
    for anomalie in dossier["anomalies"]:
        st.text(f"Anomalie : {anomalie}")

    valeurs, source = st.columns(2)
    with valeurs:
        st.markdown("**Valeurs de la facture**")
        st.caption("Le numéro d'adhérent, s'il est absent, est retrouvé par le nom.")
        lignes = [
            {"Champ": champ, "Valeur": "" if valeur is None else str(valeur)}
            for champ, valeur in dossier["valeurs"].items()
        ]
        if lignes:
            st.dataframe(lignes, hide_index=True)
        else:
            st.info("Aucune valeur : la facture n'a pas pu être lue.")
    with source:
        st.markdown("**Source contractuelle**")
        if dossier["article"]:
            st.text(f"Article {dossier['article']}")
            st.text(dossier["citation"] or "")
        else:
            st.info("Aucun article cité.")


def formulaire_decision(dossier: dict, jeton: str) -> None:
    if dossier["etat"] in DECISIONS:
        st.info("Ce dossier est déjà traité.")
        return
    if not jeton:
        st.info("Saisissez votre jeton pour décider.")
        return
    # La clé porte le numéro : on décide sur la proposition affichée, pas une autre.
    with st.form(f"decision-{dossier['id']}-{dossier['numero']}"):
        montant = dossier["montant_si_validation"]
        paiement = f"paie {montant} € (simulé)" if montant else "paiement simulé"
        libelles = {
            "VALIDE": f"Valider : {paiement}",
            "REJETE": "Rejeter",
            "CLOTURE_SANS_SUITE": "Clore sans suite",
        }
        choix = st.radio(
            "Votre décision", DECISIONS, index=None, format_func=libelles.get
        )
        motif = st.text_area(
            "Motif (obligatoire, sauf pour valider une proposition PROPOSER)"
        )
        envoye = st.form_submit_button("Enregistrer la décision", type="primary")
    if envoye and choix is None:
        st.warning("Choisissez une décision.")
    elif envoye and appeler(
        "POST",
        f"/dossiers/{dossier['id']}/decision",
        json={
            "decision": choix,
            "numero": dossier["numero"],
            "motif": motif or None,
        },
        headers={"Authorization": f"Bearer {jeton}"},
    ):
        ouvrir(dossier["id"], "Décision enregistrée.")


def page() -> None:
    st.set_page_config(page_title="Remboursements", layout="wide")
    st.title("Demandes de remboursement")
    if "message" in st.session_state:
        st.success(st.session_state.pop("message"))

    jeton = st.sidebar.text_input("Jeton du gestionnaire", type="password")
    formulaire_depot()

    dossiers = appeler("GET", "/dossiers")
    if dossiers is None:
        return
    if not dossiers:
        st.info("Aucun dossier. Déposez un justificatif pour commencer.")
        return
    etats = {d["id"]: d["etat"] for d in dossiers}
    if "a_ouvrir" in st.session_state:
        st.session_state["choix"] = st.session_state.pop("a_ouvrir")
    choix = st.selectbox(
        "Dossier", list(etats), key="choix", format_func=lambda i: f"{i} · {etats[i]}"
    )
    dossier = appeler("GET", f"/dossiers/{choix}")
    if dossier:
        afficher(dossier)
        formulaire_decision(dossier, jeton)


page()
