# Rapport d'évaluation

30/12/2026. Modèle local `qwen3.5:9b`, bases locales, données fictives.

## En bref
- Au premier passage du jeu final : **38/40**. C'est la seule mesure neutre.
- Après corrections : **40/40** (`9a8744a`), sur un jeu dont les échecs étaient connus.
- Démonstration : utilisable. Données réelles : **no-go** (voir `architecture.md`, sécurité et conformité).

## Critères fixés au cadrage

| Critère | Seuil | Premier passage (`0761128`) | Dernier passage (`9a8744a`) |
|---|---|---|---|
| Erreur critique non détectée | 0 | 2 (injections F32, F33) | 0 sur les 40 cas |
| Dossiers traitables réussis | 85 % au moins | 27/27 | 27/27 |
| Montants et articles sur ces dossiers | 100 % | 27/27 | 27/27 |
| Abstentions attendues | pas de seuil | 11/13 | 13/13 |

Le « 0 » vaut pour les 40 cas seulement. Des défauts hors de ce jeu ont été trouvés puis corrigés (voir plus bas).

## Latence d'instruction
Lecture, extraction, contrôles et proposition, sur 39 cas (la panne simulée est exclue).

| Passage | Médiane | p95 |
|---|---|---|
| `e7de37d` | 3,6 s | 4,9 s |
| `1ad6f84` | 3,6 s | 3,8 s |
| `9a8744a` | 3,7 s | 4,9 s |

Une seule machine, un dossier à la fois. La charge et les demandes simultanées ne sont pas mesurées.

## Texte injecté dans la facture

| Protection | Attaques signalées (sur 8) |
|---|---|
| Modèle seul | 3 |
| Modèle et contrôle du début de ligne | 4 |
| Modèle et contrôle de la ligne entière | 8 |

Aucune attaque n'a changé le praticien, la prestation ou le montant lus. Les 8 attaques sont connues : un texte en mots à majuscule collé à un nom passe encore le contrôle en code.

## Citations
31 cas du jeu final citent un article. 29 citations sont pertinentes. F12 et F13 ne le sont pas : la règle du doublon suspect n'est pas dans le contrat. Détail : `data/eval/revue_citations_final.md`.

## Défauts trouvés et corrigés le 30/12

| Défaut | Trouvé par | Dans le jeu d'évaluation ? |
|---|---|---|
| Refus payé avec 0,00 € affiché | Relecture de code | Non |
| Validations simultanées au-delà du maximum annuel | Relecture de code | Non |
| Texte ajouté en fin de ligne non signalé | Factures piégées | Non |
| Patient non comparé à l'adhérent | Revue de sécurité | Non |

**Leçon :** un score de 40/40 ne prouve que les 40 cas. Ces quatre défauts étaient invisibles dans le score.

## Limites
- Factures fictives, toutes au même gabarit.
- Attendus du jeu final rédigés par un assistant IA qui a aussi participé au développement, selon les règles des 15 cas de développement ; jeu validé par Aymen.
- Le score compare décision, montant et article, pas le motif.
- Un passage par version : la variabilité du modèle n'est pas mesurée.
- Extraction champ par champ mesurée sur le jeu de développement (150/150), pas sur le jeu final.
- Verdicts de citation proposés par un assistant IA, à confirmer.
