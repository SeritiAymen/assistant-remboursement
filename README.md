# Assistant de remboursement

Assistant de remboursement pour les médecines douces (ostéopathie, acupuncture, chiropraxie). Il lit une facture en PDF, applique le contrat de l'adhérent et propose un remboursement à un gestionnaire.

Toutes les données sont fictives. Le projet est une démonstration locale : il n'est **pas prêt pour des données réelles** (voir [Limites](#limites-connues)).

## Principe

**Le code calcule, l'assistant justifie, le gestionnaire décide.**

- Le modèle de langage extrait les valeurs de la facture. Il ne calcule aucun montant et n'a accès ni à la base ni à un outil.
- Le code contrôle ces valeurs, calcule le montant et cite l'article du contrat.
- Aucun paiement, même simulé, sans validation d'un gestionnaire identifié.
- En cas de doute, le système s'abstient.

## Architecture

```mermaid
flowchart LR
    G["Gestionnaire"] --> UI["Interface Streamlit<br/>port 8501"]
    UI --> API["API FastAPI<br/>port 8000"]
    API --> WF["workflow"]
    WF --> EXT["extraction"]
    WF --> CHK["checks"]
    WF --> RUL["rules<br/>calcul"]
    CHK --> RUL
    EXT --> INF["inference"]
    INF --> LLM["Ollama<br/>modèle local"]
    API --> DB[("PostgreSQL")]
```

| Dossier | Contenu |
|---|---|
| `src/remboursement/` | `api`, `workflow`, `extraction`, `checks`, `rules`, `inference` |
| `ui/` | Interface du gestionnaire |
| `scripts/` | Installation, chargement des données, ligne de commande, mesures |
| `migrations/`, `db/` | Tables et rôles PostgreSQL |
| `data/` | Contrats, référentiel, factures et jeux d'évaluation |
| `tests/` | Tests automatisés, sans appel au modèle |

Un dossier suit des états fixes ; tout passage non prévu est refusé :

```mermaid
stateDiagram-v2
    [*] --> RECU
    RECU --> EXTRAIT
    RECU --> ABSTENTION
    EXTRAIT --> CONTROLE
    CONTROLE --> CALCULE
    CONTROLE --> ABSTENTION
    CALCULE --> A_VALIDER
    A_VALIDER --> VALIDE
    A_VALIDER --> REJETE
    A_VALIDER --> CLOTURE_SANS_SUITE
    ABSTENTION --> REJETE
    ABSTENTION --> CLOTURE_SANS_SUITE
    A_VALIDER --> CONTROLE
    ABSTENTION --> CONTROLE
```

Le retour vers `CONTROLE` est prévu, mais la correction d'un dossier n'est pas encore codée.

## Prérequis

| Outil | Vérifier |
|---|---|
| Git | `git --version` |
| uv (il installe Python 3.13 si besoin) | `uv --version` |
| Docker avec Compose, démarré | `docker compose version` et `docker ps` |
| openssl | `openssl version` |
| Ollama, démarré | `ollama list` |

Télécharger le modèle (environ 6,6 Go) :

```bash
ollama pull qwen3.5:9b
```

Les mesures ont été faites avec un GPU de 8 Go. Les ports 5432, 5433, 8000 et 8501 doivent être libres.

## Installation

```bash
git clone https://github.com/SeritiAymen/assistant-remboursement.git
cd assistant-remboursement
./scripts/installer.sh
```

Le script :

1. crée `.env` avec des mots de passe aléatoires et un jeton, seulement s'il n'existe pas ;
2. démarre les bases de développement (port 5432) et de test (port 5433) ;
3. crée les rôles PostgreSQL ;
4. crée les tables ;
5. charge les données de référence.

Il peut être relancé sans rien supprimer. Il refuse un `.env` qui désigne une base distante.

Vérifier :

```bash
uv run --env-file .env pytest
```

Résultat attendu : 222 tests réussis, 2 ignorés.

## Installation à la main

Les mêmes étapes, pour comprendre ce que fait le script.

**1. Configuration.** Copier le modèle, puis renseigner `DB_HOST=127.0.0.1` et un mot de passe différent par compte (`openssl rand -hex 24`) pour `DEV` et `TEST`.

```bash
cp .env.example .env
chmod 600 .env
```

**2. Bases.**

```bash
docker compose up -d db-dev db-test
docker compose exec db-dev pg_isready -U remb_admin
docker compose exec db-test pg_isready -U remb_admin
```

**3. Rôles.** `migrateur` crée les tables ; `app`, utilisé par l'application, lit et écrit les données.

```bash
docker compose exec -T db-dev psql -U remb_admin -d remb_dev -v ON_ERROR_STOP=1 < db/roles.sql
docker compose exec db-dev psql -U remb_admin -d remb_dev
```

Dans `psql`, saisir les mots de passe du fichier `.env` :

```
\password migrateur
\password app
\q
```

Recommencer avec `db-test` et `remb_test`.

**4. Tables et données.**

```bash
uv run --env-file .env alembic -x env=dev upgrade head
uv run --env-file .env python scripts/charger_donnees.py
```

Les tables de la base de test sont créées par les tests eux-mêmes.

## Utilisation

### En ligne de commande

```bash
uv run --env-file .env python scripts/dossier.py ajouter-gestionnaire G001 "Gestionnaire fictif"
uv run --env-file .env python scripts/dossier.py instruire D-001 data/justificatifs/dev/D01.pdf
uv run --env-file .env python scripts/dossier.py voir D-001
uv run --env-file .env python scripts/dossier.py decider D-001 VALIDE --acteur G001 --proposition 1
```

Lire la proposition avec `voir` avant de décider. Un motif (`--motif`) est obligatoire, sauf pour valider une proposition de paiement.

### Avec l'API et l'interface

Créer d'abord le gestionnaire `G001` (première commande ci-dessus). Son jeton est dans la ligne `REMB_JETONS` de `.env`. Si la ligne est absente, l'ajouter avec un jeton (`openssl rand -hex 16`) ; plusieurs gestionnaires se séparent par des virgules :

```
REMB_JETONS=G001:<jeton>,G002:<jeton>
```

Puis, dans deux terminaux :

```bash
uv run --env-file .env uvicorn remboursement.api.app:app
```

```bash
uv run streamlit run ui/app.py
```

- Interface : http://127.0.0.1:8501
- Documentation de l'API : http://127.0.0.1:8000/docs

| Route | Rôle | Jeton |
|---|---|---|
| `GET /dossiers` | Liste des dossiers et leur état | non |
| `GET /dossiers/{id}` | Dernière proposition, valeurs lues, article cité | non |
| `POST /dossiers` | Dépôt d'un PDF et instruction (identifiant `D-001`) | non |
| `POST /dossiers/{id}/decision` | Décision du gestionnaire, puis paiement simulé si validée | oui |

Les PDF déposés sont conservés dans `data/depots/`, exclu de Git.

Si le modèle est indisponible, le dépôt répond 503 et rien n'est enregistré : le même identifiant peut être redéposé. Une facture illisible, ou une réponse du modèle inexploitable après trois essais, donne une abstention.

### Avec Docker

Arrêter d'abord les serveurs lancés à la main, puis :

```bash
docker compose --profile app up -d --build api ui
docker compose --profile app logs api
```

- Mêmes adresses. Autres ports : `REMB_PORT_API` et `REMB_PORT_UI`.
- Nommer `api ui` évite de démarrer aussi la base de recette.
- Entre conteneurs, la base s'appelle `db-dev` ; Ollama, resté sur le poste, `host.docker.internal`.
- Les PDF déposés sont dans le volume `depots`, et non dans `data/depots/`.
- Après un changement de code, relancer avec `--build`.

### Arrêter

```bash
docker compose --profile app stop
```

Les données sont conservées. `docker compose --profile app down -v` supprime les bases et les PDF déposés.

### Base sur un serveur distant

Mettre l'adresse et les mots de passe du serveur dans `.env.distant` (ignoré par Git), puis remplacer `.env` par `.env.distant` dans les commandes `uv run`. Ne pas utiliser `installer.sh` pour ce cas.

## Résultats mesurés

Mesures du 30/12/2026, modèle `qwen3.5:9b`, une seule machine, factures fictives au même gabarit.

| Mesure | Résultat |
|---|---|
| Jeu final de 40 cas, premier passage | 38/40 (seule mesure neutre) |
| Jeu final après corrections | 40/40, sur des échecs déjà connus |
| Durée d'instruction, 39 cas | médiane 3,7 s ; 95e centile 4,9 s |
| Texte injecté, 8 attaques connues | 3 signalées par le modèle seul, 8 avec le contrôle en code |
| Citations d'articles pertinentes | 29 sur 31 |

Un score sur 40 cas ne prouve que ces 40 cas. Détail : [rapport d'évaluation](docs/rapport_evaluation.md).

## Limites connues

- L'adhérent est identifié par le nom du patient (un numéro présent doit concorder) ; homonymes : abstention. Les ayants droit ne sont pas modélisés.
- La lecture et le dépôt de dossiers sont ouverts sans identification : usage local uniquement.
- Les jetons sont fixes, sans expiration.
- `--acteur`, en ligne de commande, n'est pas authentifié.
- L'interface n'affiche pas le PDF.
- La taille du fichier déposé n'est pas contrôlée.
- Une requête de dépôt dure le temps de l'appel au modèle.
- La création d'un gestionnaire n'est pas inscrite au journal.
- Le rôle `app` peut modifier la table `utilisateur` et l'état d'un dossier.
- La correction d'un dossier et le recalcul ne sont pas codés.

Sécurité, RGPD et AI Act : [sécurité et conformité](docs/architecture.md#sécurité-et-conformité).

## Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| `port is already allocated` | Une autre base ou application occupe le port | `docker ps`, puis arrêter le conteneur concerné |
| Abstention « praticien introuvable » sur toutes les factures | Données non chargées | `uv run --env-file .env python scripts/charger_donnees.py` |
| Dépôt refusé avec 503 | Ollama arrêté ou modèle absent | `ollama list` |
| Beaucoup de tests ignorés | Variables `DB_TEST_...` absentes de `.env` | Les ajouter et démarrer `db-test` |
| Le code modifié n'a pas d'effet dans Docker | Image non reconstruite | Relancer avec `--build` |

## Autres documents

- [Architecture](docs/architecture.md)
- [Sauvegarde et restauration](docs/sauvegarde_restauration.md)
- [Jeux de développement et d'évaluation](data/eval/README.md)
