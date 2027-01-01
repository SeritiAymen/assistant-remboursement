"""Connexion d'Alembic à la base choisie avec -x env=dev|test|recette."""

import os

from alembic import context
from sqlalchemy import URL, create_engine, pool

PORTS = {"dev": 5432, "test": 5433, "recette": 5434}

env = context.get_x_argument(as_dictionary=True).get("env")
if env not in PORTS:
    raise SystemExit("Précise la base : alembic -x env=dev|test|recette ...")

url = URL.create(
    "postgresql+psycopg",
    username="migrateur",
    password=os.environ[f"DB_{env.upper()}_MIGRATEUR_PASSWORD"],
    host=os.environ["DB_HOST"],
    port=PORTS[env],
    database=f"remb_{env}",
)

with create_engine(url, poolclass=pool.NullPool).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
