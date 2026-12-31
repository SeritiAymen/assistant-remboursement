"""cree les utilisateurs, la validation et le paiement

Revision ID: b7c4e19a5d20
Revises: 3e1aeea247a1
Create Date: 2026-12-28

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7c4e19a5d20"
down_revision: str | Sequence[str] | None = "3e1aeea247a1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE utilisateur (
            id    text PRIMARY KEY,
            nom   text NOT NULL,
            role  text NOT NULL CHECK (role IN ('gestionnaire', 'lecteur', 'admin'))
        )
    """)
    op.execute("""
        CREATE TABLE validation (
            id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            dossier_id      text NOT NULL UNIQUE REFERENCES dossier (id),
            proposition_id  bigint NOT NULL REFERENCES proposition (id),
            decision        text NOT NULL
                            CHECK (decision IN ('VALIDE', 'REJETE', 'CLOTURE_SANS_SUITE')),
            acteur          text NOT NULL REFERENCES utilisateur (id),
            motif           text,
            montant         numeric(8, 2) CHECK (montant > 0),
            quand           timestamptz NOT NULL DEFAULT now(),
            CHECK ((decision = 'VALIDE') = (montant IS NOT NULL))
        )
    """)
    op.execute("""
        CREATE TABLE paiement (
            dossier_id     text PRIMARY KEY REFERENCES dossier (id),
            validation_id  bigint NOT NULL UNIQUE REFERENCES validation (id),
            montant        numeric(8, 2) NOT NULL CHECK (montant > 0),
            quand          timestamptz NOT NULL DEFAULT now()
        )
    """)

    # Une décision porte l'identifiant d'un gestionnaire.
    op.execute("""
        CREATE FUNCTION exiger_gestionnaire() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM utilisateur
                WHERE id = NEW.acteur AND role = 'gestionnaire'
            ) THEN
                RAISE EXCEPTION 'décision réservée à un gestionnaire';
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER audit_decision_humaine
            BEFORE INSERT ON audit
            FOR EACH ROW
            WHEN (NEW.vers IN ('VALIDE', 'REJETE', 'CLOTURE_SANS_SUITE'))
            EXECUTE FUNCTION exiger_gestionnaire()
    """)
    op.execute("""
        CREATE TRIGGER validation_par_gestionnaire
            BEFORE INSERT ON validation
            FOR EACH ROW EXECUTE FUNCTION exiger_gestionnaire()
    """)

    # Aucun paiement sans une validation du même dossier et du même montant.
    op.execute("""
        CREATE FUNCTION exiger_validation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM validation
                WHERE id = NEW.validation_id AND dossier_id = NEW.dossier_id
                  AND decision = 'VALIDE' AND montant = NEW.montant
            ) THEN
                RAISE EXCEPTION 'paiement sans validation correspondante';
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER paiement_valide
            BEFORE INSERT ON paiement
            FOR EACH ROW EXECUTE FUNCTION exiger_validation()
    """)

    op.execute("""
        CREATE FUNCTION refuser_modification() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% en ajout seul', TG_TABLE_NAME;
        END
        $$
    """)
    for table in ("validation", "paiement"):
        op.execute(f"""
            CREATE TRIGGER {table}_sans_modification
                BEFORE UPDATE OR DELETE OR TRUNCATE ON {table}
                FOR EACH STATEMENT EXECUTE FUNCTION refuser_modification()
        """)


def downgrade() -> None:
    op.execute("DROP TRIGGER audit_decision_humaine ON audit")
    op.execute("DROP TABLE paiement")
    op.execute("DROP TABLE validation")
    op.execute("DROP TABLE utilisateur")
    op.execute("DROP FUNCTION exiger_gestionnaire()")
    op.execute("DROP FUNCTION exiger_validation()")
    op.execute("DROP FUNCTION refuser_modification()")
