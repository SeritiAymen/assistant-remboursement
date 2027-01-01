# Architecture

## Besoin et principe

Un gestionnaire reçoit une facture de soins en PDF. Il doit savoir si elle est remboursable, combien, et au titre de quel article du contrat.

**Le code calcule, l'assistant justifie, le gestionnaire décide.** Le modèle de langage ne fait qu'une chose : lire la facture et en tirer des champs. Tout ce qui engage de l'argent est écrit en code, testable et rejouable.

## Vue d'ensemble

```mermaid
flowchart LR
    G["Gestionnaire"] -->|dépose, lit, décide| S["Assistant de remboursement"]
    F["Facture PDF<br/>source non fiable"] -.-> S
    S -->|texte de la facture| M["Modèle local"]
    M -->|champs structurés| S
```

Le modèle reçoit le texte de la facture et le schéma des champs attendus. Il n'a accès ni à la base, ni au calcul, ni à aucun outil.

## Composants

```mermaid
flowchart LR
    G["Gestionnaire"] --> UI["Interface<br/>Streamlit"]
    UI -->|HTTP| API["API<br/>FastAPI"]
    CLI["Ligne de commande"] --> WF
    API --> WF["Logique métier<br/>paquet remboursement"]
    WF -->|HTTP| OL["Ollama"]
    WF -->|compte app| DB[("PostgreSQL")]
```

| Composant | Rôle | Ce qu'il ne fait pas |
|---|---|---|
| Interface | Déposer, consulter, décider | Accéder à la base |
| API | Vérifier la demande et le jeton, ouvrir la transaction | Appliquer les règles |
| Paquet `remboursement` | Extraire, contrôler, calculer, enregistrer | |
| Ollama | Exécuter le modèle `qwen3.5:9b` | Calculer un montant |
| PostgreSQL | Conserver les données et refuser les écritures interdites | |

L'API et la ligne de commande appellent le même code : une règle n'est écrite qu'une fois.

## Modules

Un seul programme, découpé en modules aux dépendances contrôlées (« monolithe modulaire »).

```mermaid
flowchart TB
    API["api"] --> WF["workflow"]
    WF --> EXT["extraction"]
    WF --> CHK["checks"]
    WF --> RUL["rules"]
    CHK --> RUL
    EXT --> INF["inference"]
```

| Module | Responsabilité | Peut importer |
|---|---|---|
| `inference` | Appeler le modèle et valider la forme de sa réponse | rien |
| `extraction` | Lire le PDF, produire les champs, vérifier leur cohérence | `inference` |
| `checks` | Retrouver adhérent et praticien, éligibilité, doublons | `rules` |
| `rules` | Barèmes et calcul du montant | rien |
| `workflow` | Enchaîner les étapes, les états, le journal, la décision | `extraction`, `checks`, `rules` |
| `api` | Exposer le service | `workflow` |

`tests/test_architecture.py` fait échouer la CI si un module importe ce qu'il n'a pas le droit d'importer.

## Parcours d'un dossier

```mermaid
flowchart TD
    P["Dépôt du PDF"] --> L{"Lecture et<br/>extraction"}
    L -->|facture illisible| A["ABSTENTION"]
    L --> C{"Contrôles du texte"}
    C -->|anomalie| A
    C --> R{"Adhérent et praticien<br/>reconnus ?"}
    R -->|non| A
    R --> E{"Éligibilité"}
    E -->|cas incertain| A
    E -->|refus : montant 0| V["A_VALIDER"]
    E -->|accord : montant calculé| V
    V --> D{"Décision du<br/>gestionnaire"}
    A --> D
    D -->|valider, depuis A_VALIDER| PAY["VALIDE<br/>paiement simulé"]
    D -->|rejeter| REJ["REJETE"]
    D -->|clore| CL["CLOTURE_SANS_SUITE"]
```

Points à retenir :

- **Contrôles du texte.** Chaque valeur extraite doit se trouver dans la facture, frais de séance plus frais annexes doivent égaler le total, le total en chiffres doit correspondre au total en lettres, et aucune ligne inconnue ne doit apparaître. Ce dernier contrôle ne dépend pas du modèle.
- **Panne du modèle.** Trois essais au plus. Si le service ne répond pas, rien n'est enregistré et le dépôt répond 503.
- **Refus.** Le système propose, il ne rejette pas lui-même. Le gestionnaire peut payer malgré un refus, avec un motif obligatoire.
- **Avant de payer.** L'éligibilité est revérifiée, car l'historique a pu changer. Un verrou par adhérent fait passer ses validations une à une, pour ne pas dépasser le maximum annuel.
- **Une seule décision, un seul paiement** par dossier.

## Données

| Table | Contenu | Modifiable après écriture |
|---|---|---|
| `adherent`, `praticien`, `remboursement` | Référentiel et historique | oui |
| `utilisateur` | Gestionnaires et rôles | oui |
| `dossier` | Identifiant et état | oui |
| `proposition` | Valeurs lues, décision proposée, montant, article, empreintes | non |
| `validation` | Qui a décidé quoi, avec le motif | non |
| `paiement` | Paiement simulé | non |
| `audit` | Chaque changement d'état : de, vers, acteur, date | non |

Les règles essentielles sont répétées dans la base, par des contraintes et des déclencheurs : une décision exige un gestionnaire, un paiement exige une validation du même montant, les quatre dernières tables refusent modification et suppression. Une erreur dans le code ne suffit donc pas à les contourner.

| Compte PostgreSQL | Droits |
|---|---|
| `remb_admin` | Administration, à l'installation seulement |
| `migrateur` | Crée et modifie les tables |
| `app` | Lit et écrit les données ; utilisé par l'application |

La proposition garde l'empreinte du PDF et celle du barème : on peut prouver sur quoi la décision a été prise.

## Choix faits

| Choix | Écarté | Pourquoi | Quand choisir autrement |
|---|---|---|---|
| Monolithe modulaire | Microservices | Un développeur : un seul déploiement, des frontières testées | Équipes séparées, ou un module à faire monter en charge seul |
| Étapes fixes et machine à états | Agent qui choisit ses étapes | Le parcours est connu et doit être prévisible, testable et traçable | Étapes impossibles à décrire à l'avance, avec des actions réversibles |
| Calcul en code, hors modèle | Montant calculé par le modèle | Exact et reproductible | Jamais pour un montant |
| Modèle local | API d'un fournisseur | Coût nul, aucune donnée de santé envoyée dehors | Matériel insuffisant ou qualité non atteinte, après accord sur les données |
| Sortie au schéma, validée | Texte libre à analyser | Une réponse mal formée est rejetée et retentée | Réponse destinée à être lue par une personne |
| Interface de fournisseur unique | Appels au modèle dispersés | Changer de modèle sans toucher au métier, tester avec un faux | Script jetable |
| PostgreSQL avec deux comptes applicatifs | Un seul compte | L'application ne peut pas modifier la structure | Prototype sans donnée à protéger |
| Alembic | Scripts SQL lancés à la main | Version suivie, retour arrière, même schéma partout | Base non versionnée et jetable |
| Docker Compose | Orchestrateur de conteneurs | Une machine suffit | Plusieurs machines, haute disponibilité |
| Tests avec un faux modèle | Vrai modèle en CI | Rapide, gratuit, reproductible | L'évaluation, lancée à part, utilise le vrai modèle |

Changer de modèle impose de relancer l'évaluation : l'interface est la même, pas le comportement.

## Sécurité et conformité

**Démonstration locale sur données fictives : oui. Données réelles : non.** Ce qui suit n'est pas un avis juridique.

- **En place :** modèle local sans accès aux outils ni à la base, contrôle du texte de la facture en code, décision humaine obligatoire, historique non modifiable, jeton exigé pour décider.
- **Bloquant pour des données réelles :** la lecture et le dépôt des dossiers sont ouverts sans identification, le gestionnaire ne voit pas le PDF, aucune durée de conservation n'est définie.
- **RGPD :** les données de santé demandent une base légale, une information des adhérents et probablement une analyse d'impact. Rien de cela n'est instruit.
- **AI Act :** système d'IA, probablement pas à haut risque pour le traitement d'un remboursement, à confirmer par un juriste.

## Ce qui manquerait en production

- Identification sur toutes les routes, comptes avec mot de passe, jetons qui expirent, chiffrement des échanges.
- Affichage du PDF à côté des valeurs lues, pour que la validation soit un vrai contrôle.
- Enregistrement du modèle, de la version du prompt et de la durée de chaque appel.
- Traitement asynchrone du dépôt, pour ne pas faire attendre pendant l'appel au modèle.
- Sauvegardes planifiées et stockées sur une autre machine.
- Durées de conservation et purge des données personnelles.
- Correction d'un dossier et recalcul.

Les limites détaillées sont dans le [README](../README.md#limites-connues) ; les mesures dans le [rapport d'évaluation](rapport_evaluation.md).
