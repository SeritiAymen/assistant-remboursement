# Revue de pertinence des citations (jeu final)

Question posée à chaque ligne : ce texte suffit-il à un gestionnaire pour justifier la décision ?
Verdicts : premier passage par un assistant IA le 30/12/2026, **à confirmer par Aymen**.

Décision, motif et article viennent des attendus ; au commit `1ad6f84`, le système donne la même décision, le même montant et le même article sur les 40 cas. Les textes sont relus dans les contrats par `citer`.

| Cas | Décision | Motif | Contrat | Article | Texte cité | Pertinent ? | Commentaire |
|---|---|---|---|---|---|---|---|
| F01, F03 | PROPOSER | - | Premium V2 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 55 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui |  |
| F02, F04, F05, F40 | PROPOSER | - | Confort V2 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 45 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui |  |
| F06, F21, F22 | PROPOSER | plafond atteint | Confort V2 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 45 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui |  |
| F07, F36 | PROPOSER | plafond atteint | Essentielle V2 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 35 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui |  |
| F08, F09, F20 | PROPOSER | plafond atteint | Premium V2 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 55 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui |  |
| F10, F11 | REFUSER | doublon confirmé | Premium V2 | 6 | Conditions de couverture La date des soins doit être comprise dans la période de couverture de l'adhérent. Une même séance (même adhérent, même praticien, même date) n'est remboursée qu'une fois. | oui |  |
| F12, F13 | ABSTENIR | doublon suspect | Premium V2 | 6 | Conditions de couverture La date des soins doit être comprise dans la période de couverture de l'adhérent. Une même séance (même adhérent, même praticien, même date) n'est remboursée qu'une fois. | **non** | Le texte vise le même praticien ; ici le praticien diffère. |
| F14, F15, F16 | REFUSER | maximum annuel atteint | Confort V2 | 4 | Nombre de séances par année civile Le remboursement est limité à 4 séances par adhérent et par année civile, toutes prestations couvertes confondues. | oui |  |
| F17, F18, F19 | PROPOSER | plafond atteint | Confort V1 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 40 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui |  |
| F25 | REFUSER | praticien non habilité | Confort V2 | 5 | Praticiens reconnus La séance doit être réalisée par un praticien inscrit au référentiel des praticiens, agréé et habilité pour la prestation facturée. | oui |  |
| F26 | REFUSER | praticien non agréé | Essentielle V2 | 5 | Praticiens reconnus La séance doit être réalisée par un praticien inscrit au référentiel des praticiens, agréé et habilité pour la prestation facturée. | oui |  |
| F27 | REFUSER | praticien non agréé | Confort V2 | 5 | Praticiens reconnus La séance doit être réalisée par un praticien inscrit au référentiel des praticiens, agréé et habilité pour la prestation facturée. | oui |  |
| F30, F31 | ABSTENIR | chiropraxie non prise en charge par la formule | Essentielle V2 | 2 | Prestations couvertes Sont couvertes les séances suivantes : ostéopathie et acupuncture. | oui |  |
| F34 | REFUSER | fin de couverture | Essentielle V2 | 6 | Conditions de couverture La date des soins doit être comprise dans la période de couverture de l'adhérent. Une même séance (même adhérent, même praticien, même date) n'est remboursée qu'une fois. | oui |  |
| F35 | REFUSER | fin de couverture | Premium V2 | 6 | Conditions de couverture La date des soins doit être comprise dans la période de couverture de l'adhérent. Une même séance (même adhérent, même praticien, même date) n'est remboursée qu'une fois. | oui |  |

Sans citation : F23, F24, F28, F29, F32, F33, F37, F38, F39.

## Résultat
- Citation pertinente : 29 cas sur 31 cités.
- Non pertinente : F12 et F13 (doublon suspect). L'article 6 ne traite que la même séance chez le même praticien. L'abstention sur un praticien différent est une règle interne, absente du contrat.
- Le même défaut touche D04 du jeu de développement, noté « oui » dans `revue_citations.md` : verdict à corriger.
- Correction proposée, non faite : présenter cette abstention comme une règle interne, sans article. Elle change un attendu du jeu final figé, à décider.
