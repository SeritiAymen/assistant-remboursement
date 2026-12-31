# Sauvegarde et restauration

Procédure pour la base `edc_dev` installée sur ce poste. La restauration doit être testée, avec vérification de la version de migration et des nombres de lignes. Les commandes se lancent depuis la racine du dépôt, Docker démarré.

```bash
dc="docker compose exec -T db-dev"
```

## Sauvegarder

```bash
mkdir -p ~/sauvegardes
$dc pg_dump -U edc_admin -d edc_dev -Fc > ~/sauvegardes/edc_dev.dump.tmp \
  && mv ~/sauvegardes/edc_dev.dump.tmp ~/sauvegardes/edc_dev.dump
ls -lh ~/sauvegardes
```

Le fichier est hors du dépôt Git. La sauvegarde précédente n'est remplacée que si la nouvelle réussit.

## Tester la restauration

La sauvegarde est rechargée dans une base neuve, `edc_dev` n'est pas touchée.

```bash
sql="select 'version', version_num from alembic_version
union all select 'adherent', count(*)::text from adherent
union all select 'praticien', count(*)::text from praticien
union all select 'remboursement', count(*)::text from remboursement
union all select 'dossier', count(*)::text from dossier
union all select 'proposition', count(*)::text from proposition
union all select 'validation', count(*)::text from validation
union all select 'paiement', count(*)::text from paiement
union all select 'audit', count(*)::text from audit
union all select 'utilisateur', count(*)::text from utilisateur
union all select 'total_paye', sum(montant)::text from paiement
order by 1"

# Chaque « && » arrête la suite si une commande échoue.
$dc dropdb -U edc_admin --if-exists edc_restauration \
  && $dc createdb -U edc_admin edc_restauration \
  && $dc pg_restore -U edc_admin -d edc_restauration --exit-on-error < ~/sauvegardes/edc_dev.dump \
  && $dc psql -U edc_admin -d edc_dev -tAc "$sql" > ~/sauvegardes/avant.txt \
  && $dc psql -U edc_admin -d edc_restauration -tAc "$sql" > ~/sauvegardes/apres.txt \
  && diff ~/sauvegardes/avant.txt ~/sauvegardes/apres.txt && echo IDENTIQUES
```

Aucune écriture dans `edc_dev` entre la sauvegarde et la comparaison. Une fois le test fini, supprimer la base de test :

```bash
$dc dropdb -U edc_admin edc_restauration
```

## Restaurer après une perte

Si `edc_dev` est perdue : lancer `./scripts/installer.sh`, qui recrée les rôles et les tables, puis recharger la sauvegarde. `--clean` remplace le contenu de la base.

Arrêter d'abord l'API et l'interface :

```bash
docker compose --profile app stop api ui
```

```bash
$dc pg_restore -U edc_admin -d edc_dev --clean --if-exists --exit-on-error < ~/sauvegardes/edc_dev.dump
```

Cette procédure n'a pas été testée.

## Preuve du 30/12/2026

Restauration dans `edc_restauration` : comptes identiques sur 9 tables (dont 100 adhérents, 504 remboursements, 13 dossiers, 57 lignes d'audit) et total payé identique (195,00 €). Version de migration identique (`b7c4e19a5d20`). Sauvegarde de 38 Ko. Résultat obtenu avec ces commandes, sous les anciens noms (`-p edc-local`, `.env.local`).

## Limites

- La sauvegarde est sur la même machine que la base : une panne de disque détruit les deux.
- Les PDF déposés (volume `depots`) ne sont pas sauvegardés. Après une restauration ancienne, un PDF resté dans le volume bloque le redépôt du même identifiant (409).
- Les rôles PostgreSQL et les fichiers `.env` ne sont pas dans la sauvegarde.
- Commandes manuelles : ni script, ni planification, ni rétention.
- Bases distantes et recette non traitées ; RPO et RTO non mesurés.
- La comparaison porte sur des comptes et un total, pas sur le contenu ligne à ligne.
