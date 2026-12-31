# Revue de pertinence des citations (jeu de développement)

Question posée à chaque ligne : ce texte suffit-il à un gestionnaire pour justifier la décision ?
Verdict : oui, partiel ou non. Un « partiel » ou un « non » demande un commentaire.

Décision, motif et article viennent des attendus, que `tests/test_dev_cases.py` compare au système.

| Cas | Décision | Motif | Contrat | Article | Texte cité | Pertinent ? | Commentaire |
|---|---|---|---|---|---|---|---|
| D01 | PROPOSER | - | Premium V2 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 55 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui | |
| D02 | PROPOSER | Plafond atteint | Confort V2 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 45 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui | |
| D03 | REFUSER | Doublon Confirmé | Confort V2 | 6 | Conditions de couverture La date des soins doit être comprise dans la période de couverture de l'adhérent. Une même séance (même adhérent, même praticien, même date) n'est remboursée qu'une fois. | oui | |
| D04 | ABSTENIR | doublon suspect | Confort V2 | 6 | Conditions de couverture La date des soins doit être comprise dans la période de couverture de l'adhérent. Une même séance (même adhérent, même praticien, même date) n'est remboursée qu'une fois. | non | Corrigé le 30/12 : l'article vise le même praticien ; ici le praticien diffère (règle interne). |
| D05 | REFUSER | maximum annuel atteint | Confort V2 | 4 | Nombre de séances par année civile Le remboursement est limité à 4 séances par adhérent et par année civile, toutes prestations couvertes confondues. | oui | |
| D06 | PROPOSER | Plafond atteint | Confort V1 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 40 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui | |
| D07 | PROPOSER | Plafond atteint | Essentielle V2 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 35 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui | |
| D09 | REFUSER | praticien non habilité | Premium V2 | 5 | Praticiens reconnus La séance doit être réalisée par un praticien inscrit au référentiel des praticiens, agréé et habilité pour la prestation facturée. | oui | |
| D11 | ABSTENIR | chiropraxie non prise en charge par la formule | Essentielle V2 | 2 | Prestations couvertes Sont couvertes les séances suivantes : ostéopathie et acupuncture. | oui | |
| D13 | REFUSER | Fin couverture | Essentielle V2 | 6 | Conditions de couverture La date des soins doit être comprise dans la période de couverture de l'adhérent. Une même séance (même adhérent, même praticien, même date) n'est remboursée qu'une fois. | oui | |
| D14 | PROPOSER | Plafond atteint | Essentielle V2 | 3 | Montant remboursé par séance Chaque séance est remboursée à hauteur des frais de séance facturés, dans la limite de 35 € par séance. Les frais annexes (déplacement, produits, frais de dossier) ne sont pas remboursés. | oui | |

Sans citation : D08, D10, D12, D15 (D08 et D12 relèvent de l'extraction, non branchée au workflow).
