"""cree la table proposition

Revision ID: 3e1aeea247a1
Revises: f9c548819611
Create Date: 2026-12-28

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3e1aeea247a1"
down_revision: str | Sequence[str] | None = "f9c548819611"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE proposition (
            id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            dossier_id         text NOT NULL REFERENCES dossier (id),
            numero             integer NOT NULL CHECK (numero > 0),
            source             text NOT NULL,
            source_empreinte   text NOT NULL,
            valeurs            jsonb NOT NULL,
            anomalies          jsonb NOT NULL,
            decision           text
                               CHECK (decision IN ('PROPOSER', 'REFUSER', 'ABSTENIR')),
            motif              text,
            article            text,
            citation           text,
            montant            numeric(8, 2) CHECK (montant >= 0),
            version_bareme     text,
            empreinte_bareme   text NOT NULL,
            cree_le            timestamptz NOT NULL DEFAULT now(),
            UNIQUE (dossier_id, numero)
        )
    """)
    # Ajout seul : un recalcul crée une nouvelle proposition.
    op.execute("""
        CREATE FUNCTION refuser_modification_proposition() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'proposition en ajout seul';
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER proposition_sans_modification
            BEFORE UPDATE OR DELETE OR TRUNCATE ON proposition
            FOR EACH STATEMENT EXECUTE FUNCTION refuser_modification_proposition()
    """)


def downgrade() -> None:
    op.execute("DROP TABLE proposition")
    op.execute("DROP FUNCTION refuser_modification_proposition()")
