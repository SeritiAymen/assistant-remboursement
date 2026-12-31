"""cree le dossier et le journal d audit

Revision ID: f9c548819611
Revises: 8891388ca771
Create Date: 2026-12-27 21:48:56.701957

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f9c548819611"
down_revision: str | Sequence[str] | None = "8891388ca771"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE dossier (
            id            text PRIMARY KEY,
            etat          text NOT NULL
                          CHECK (etat IN ('RECU', 'EXTRAIT', 'CONTROLE', 'CALCULE', 'ABSTENTION', 'A_VALIDER', 'VALIDE', 'REJETE', 'CLOTURE_SANS_SUITE'))
        )
    """)
    op.execute("""
        CREATE TABLE audit (
            id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            dossier_id  text NOT NULL REFERENCES dossier (id),
            de          text NOT NULL
                        CHECK (de IN ('RECU', 'EXTRAIT', 'CONTROLE', 'CALCULE', 'ABSTENTION', 'A_VALIDER', 'VALIDE', 'REJETE', 'CLOTURE_SANS_SUITE')),
            vers        text NOT NULL
                        CHECK (vers IN ('RECU', 'EXTRAIT', 'CONTROLE', 'CALCULE', 'ABSTENTION', 'A_VALIDER', 'VALIDE', 'REJETE', 'CLOTURE_SANS_SUITE')),
            acteur      text NOT NULL,
            quand       TIMESTAMPTZ NOT NULL DEFAULT now(),
            motif       text,
            version     text
        )
    """)
    # Journal en ajout seul : la base refuse toute réécriture.
    op.execute("""
        CREATE FUNCTION refuser_modification_audit() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'journal d''audit en ajout seul';
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER audit_sans_modification
            BEFORE UPDATE OR DELETE OR TRUNCATE ON audit
            FOR EACH STATEMENT EXECUTE FUNCTION refuser_modification_audit()
    """)


def downgrade() -> None:
    op.execute("DROP TABLE audit")
    op.execute("DROP FUNCTION refuser_modification_audit()")
    op.execute("DROP TABLE dossier")
