#!/usr/bin/env bash
# Installe le projet sur ce poste : fichier .env, bases dev et test, rôles, tables, données.
# Relançable : rien n'est supprimé, un .env existant est conservé.
set -euo pipefail
cd "$(dirname "$0")/.."

# 1. Fichier .env (ignoré par Git), créé seulement s'il n'existe pas
if [ ! -f .env ]; then
  (
    umask 077
    echo "DB_HOST=127.0.0.1"
    # recette n'est pas démarrée ici, mais « docker compose up » la lancerait : il lui faut un mot de passe
    for E in DEV TEST RECETTE; do
      echo "DB_${E}_ADMIN_USER=remb_admin"
      for R in ADMIN MIGRATEUR APP; do
        echo "DB_${E}_${R}_PASSWORD=$(openssl rand -hex 24)"
      done
    done
    echo "REMB_JETONS=G001:$(openssl rand -hex 16)"
  ) > .env
  echo ".env créé"
fi
set -a
. ./.env
set +a

# Garde-fou : ce script change des mots de passe, il ne doit pas viser une base distante
if [ "$DB_HOST" != "127.0.0.1" ]; then
  echo "Arrêt : .env désigne $DB_HOST. Ce script n'installe que sur ce poste (DB_HOST=127.0.0.1)." >&2
  exit 1
fi

# 2. Les bases de développement et de test
docker compose up -d db-dev db-test

for env in dev test; do
  E=${env^^}
  psql=(docker compose exec -T "db-$env" psql -U remb_admin -d "remb_$env" -v ON_ERROR_STOP=1 -q)

  until docker compose exec -T "db-$env" pg_isready -q -h 127.0.0.1 -U remb_admin; do sleep 1; done

  # 3. Rôles, puis leurs mots de passe (envoyés par l'entrée standard, pas en argument)
  if [ -z "$("${psql[@]}" -tAc "select 1 from pg_roles where rolname = 'migrateur'")" ]; then
    "${psql[@]}" < db/roles.sql
  fi
  migrateur="DB_${E}_MIGRATEUR_PASSWORD"
  app="DB_${E}_APP_PASSWORD"
  "${psql[@]}" <<SQL
ALTER ROLE migrateur PASSWORD '${!migrateur}';
ALTER ROLE app PASSWORD '${!app}';
SQL

  # 4. Tables
  uv run --env-file .env alembic -x "env=$env" upgrade head
done

# 5. Données de référence dans la base de développement
uv run --env-file .env python scripts/charger_donnees.py

echo "Installation terminée."
