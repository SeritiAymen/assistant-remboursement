"""cree les tables de reference

Revision ID: 8891388ca771
Revises:
Create Date: 2026-12-22 21:35:29.470279

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8891388ca771"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE adherent (
            id            text PRIMARY KEY,
            nom           text NOT NULL,
            formule       text NOT NULL
                          CHECK (formule IN ('Essentielle', 'Confort', 'Premium')),
            date_debut    date NOT NULL,
            date_fin      date,
            CHECK (date_fin >= date_debut)
        )
    """)
    op.execute("""
        CREATE TABLE praticien (
            id            text PRIMARY KEY,
            nom           text NOT NULL,
            prestations   text[] NOT NULL,
            agree         boolean NOT NULL,
            CHECK (cardinality(prestations) > 0),
            CHECK (prestations <@ ARRAY['osteopathie', 'acupuncture', 'chiropraxie'])
        )
    """)
    op.execute("""
        CREATE TABLE remboursement (
            id                text PRIMARY KEY,
            adherent_id       text NOT NULL REFERENCES adherent (id),
            praticien_id      text NOT NULL REFERENCES praticien (id),
            prestation        text NOT NULL
                              CHECK (prestation IN ('osteopathie', 'acupuncture', 'chiropraxie')),
            date_soins        date NOT NULL,
            montant_facture   numeric(8, 2) NOT NULL CHECK (montant_facture > 0),
            montant_rembourse numeric(8, 2) NOT NULL CHECK (montant_rembourse > 0),
            UNIQUE (adherent_id, praticien_id, date_soins)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE remboursement")
    op.execute("DROP TABLE praticien")
    op.execute("DROP TABLE adherent")
