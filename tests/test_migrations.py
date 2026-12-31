"""Les migrations montent, redescendent et remontent sur la base de test."""

import os
from argparse import Namespace
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

ROOT = Path(__file__).parents[1]


@pytest.mark.skipif(
    "DB_TEST_MIGRATEUR_PASSWORD" not in os.environ, reason="base de test non configurée"
)
def test_migrations_go_up_and_down():
    # Toujours la base de test : ce test supprime les tables.
    config = Config(ROOT / "alembic.ini", cmd_opts=Namespace(x=["env=test"]))

    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
