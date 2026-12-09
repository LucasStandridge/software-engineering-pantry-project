"""Protect backend-managed PostgreSQL tables.

Revision ID: 71a1b2c3d4e5
Revises: 68a1b2c3d4e5
"""

from alembic import op

revision = "71a1b2c3d4e5"
down_revision = "68a1b2c3d4e5"
branch_labels = None
depends_on = None


PROTECTED_TABLES = (
    "grocery_items",
    "food_lifecycle_events",
    "alembic_version",
)


def upgrade():
    connection = op.get_bind()

    # SQLite is used for local development and automated tests.
    # PostgreSQL-specific security controls do not apply there.
    if connection.dialect.name != "postgresql":
        return

    for table in PROTECTED_TABLES:
        op.execute(
            f'ALTER TABLE public."{table}" '
            'ENABLE ROW LEVEL SECURITY'
        )

        op.execute(
            f'REVOKE ALL PRIVILEGES ON TABLE '
            f'public."{table}" FROM PUBLIC'
        )

    # Supabase roles may not exist in standalone PostgreSQL.
    op.execute("""
        DO $$
        DECLARE
            role_name text;
            table_name text;
            sequence_name text;
        BEGIN
            FOREACH role_name IN ARRAY
                ARRAY['anon', 'authenticated']
            LOOP
                IF EXISTS (
                    SELECT 1 FROM pg_roles
                    WHERE rolname = role_name
                ) THEN
                    FOREACH table_name IN ARRAY
                        ARRAY[
                            'grocery_items',
                            'food_lifecycle_events',
                            'alembic_version'
                        ]
                    LOOP
                        EXECUTE format(
                            'REVOKE ALL PRIVILEGES ON TABLE public.%I FROM %I',
                            table_name,
                            role_name
                        );
                    END LOOP;

                    sequence_name := pg_get_serial_sequence(
                        'public.food_lifecycle_events', 'id'
                    );

                    IF sequence_name IS NOT NULL THEN
                        EXECUTE format(
                            'REVOKE ALL PRIVILEGES ON SEQUENCE %s FROM %I',
                            sequence_name,
                            role_name
                        );
                    END IF;
                END IF;
            END LOOP;

            sequence_name := pg_get_serial_sequence(
                'public.food_lifecycle_events', 'id'
            );

            IF sequence_name IS NOT NULL THEN
                EXECUTE format(
                    'REVOKE ALL PRIVILEGES ON SEQUENCE %s FROM PUBLIC',
                    sequence_name
                );
            END IF;
        END $$;
    """)


def downgrade():
    # Intentionally retain security protections.
    # Downgrading must not silently restore unauthorized access.
    pass
