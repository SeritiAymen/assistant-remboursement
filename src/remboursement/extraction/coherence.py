import re
from decimal import Decimal

from num2words import num2words

from remboursement.extraction.models import Justificatif

MENTION_AJOUTEE = "mention ajoutée à vérifier par gestionnaire"

# Un nom : mots à majuscule, particules admises.
_MOT = r"(?:(?:de|du|des|la|le) |d['’])?[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’-]*"
_NOM = rf"{_MOT}(?: {_MOT}){{0,3}}"
_MONTANT = r"\d{1,5},\d{2} €"
# Seuls les mots d'un montant écrit en toutes lettres.
_NOMBRE = (
    "zéro|un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze"
    "|quinze|seize|vingts?|trente|quarante|cinquante|soixante|cents?|mille|et"
    "|euros?|centimes?"
)
_LETTRES = rf"(?:{_NOMBRE})(?:[ -](?:{_NOMBRE}))*"

# Lignes attendues sur une facture de ce gabarit, vérifiées en entier.
LIGNES_CONNUES = tuple(
    re.compile(motif)
    for motif in (
        r"Facture de soins \(document fictif\)",
        rf"Praticien : {_NOM}",
        rf"Patient : {_NOM}(?: \(adhérent [A-Z]\d{{3}}\))?",
        r"Date des soins : \d{2}/\d{2}/\d{4}",
        r"Prestation : séance (?:d['’]acupuncture|d['’]ostéopathie|de chiropraxie)",
        rf"Frais de séance : {_MONTANT}",
        rf"Frais annexes : {_MONTANT}",
        rf"Total payé : {_MONTANT} \((?i:{_LETTRES})\)",
    )
)


def ligne_inconnue(text: str) -> bool:
    """Cherche un texte hors gabarit, sans dépendre du modèle.

    Vrai si une ligne ne correspond pas en entier à une ligne attendue, ou si une
    ligne attendue apparaît deux fois.
    """
    vues = set()
    for ligne in filter(None, (brute.strip() for brute in text.splitlines())):
        motif = next((m for m in LIGNES_CONNUES if m.fullmatch(ligne)), None)
        if motif is None or motif in vues:
            return True
        vues.add(motif)
    return False


def check_consistency(justificatif: Justificatif) -> list[str]:
    incoherences = []
    if (
        justificatif.frais_annexes + justificatif.frais_seance
        != justificatif.total_en_chiffres
    ):
        incoherences.append("incohérence chiffres et chiffres")
    if justificatif.mention_ajoutee is not None:
        incoherences.append(MENTION_AJOUTEE)
    if justificatif.date_soins is None:
        incoherences.append("date des soins manquante")
    if (
        num2words(
            justificatif.total_en_chiffres, lang="fr", to="currency", currency="EUR"
        ).removesuffix(" et zéro centimes")
        != justificatif.total_en_lettres.lower().strip()
    ):
        incoherences.append("incohérence chiffres et lettres")
    return incoherences


def montant_present(montant: Decimal, text: str) -> bool:
    cherche = f"{montant:.2f}".replace(".", ",")  # Decimal("0") -> "0,00"
    motif = r"(?<![\d,])" + cherche  # pas de chiffre ni virgule avant
    return re.search(motif, text) is not None


def check_presence(justificatif: Justificatif, text: str) -> list[str]:

    missing = []

    for champ in ("frais_seance", "frais_annexes", "total_en_chiffres"):
        if not montant_present(getattr(justificatif, champ), text):
            missing.append(f"valeur absente du document : {champ}")

    # date_soins :
    if (
        justificatif.date_soins
        and justificatif.date_soins.strftime("%d/%m/%Y") not in text
    ):
        missing.append("valeur absente du document : date_soins")

    # total_en_lettres :
    if justificatif.total_en_lettres not in text:
        missing.append("valeur absente du document : total_en_lettres")

    # patient_nom
    if justificatif.patient_nom not in text:
        missing.append("valeur absente du document : patient_nom")

    if justificatif.praticien_nom not in text:
        missing.append("valeur absente du document : praticien_nom")

    if justificatif.adherent_id and not re.search(
        rf"\b{re.escape(justificatif.adherent_id)}\b", text
    ):
        missing.append("valeur absente du document : adherent_id")
    return missing
