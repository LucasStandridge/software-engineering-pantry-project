"""Tests for Alembic database migrations."""

import pytest
from flask_migrate import upgrade, downgrade
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from backend.app import create_app
from backend.extensions import db


@pytest.fixture
def migration_app(tmp_path):
    """Configure an isolated SQLite database for migration tests."""
    test_db = tmp_path / "migration_test.db"

    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{test_db}",
    })

    yield app


def test_initial_migration_creates_inventory_table(migration_app):
    """Verify Alembic creates the inventory table."""
    with migration_app.app_context():
        upgrade()

        inspector = inspect(db.engine)

        assert "inventory_items" in inspector.get_table_names()
        assert inspector.get_pk_constraint("inventory_items")["constrained_columns"] == ["id"]

        columns = {
            column["name"]: column
            for column in inspector.get_columns("inventory_items")
        }

        expected_columns = {
            "id",
            "item_name",
            "quantity",
            "unit",
            "storage_location",
            "expiration_date",
            "created_at",
            "updated_at",
            "category",
            "user_id",
        }

        assert set(columns) == expected_columns

        required_columns = {
            "id",
            "item_name",
            "quantity",
            "unit",
            "storage_location",
            "created_at",
            "updated_at",
            "category",
            "user_id",
        }

        for name in required_columns:
            assert columns[name]["nullable"] is False

        assert columns["expiration_date"]["nullable"] is True

def test_migration_downgrade_and_reapply(migration_app):
    """Verify migrations can be rolled back and reapplied."""
    with migration_app.app_context():
        upgrade()

        assert "inventory_items" in inspect(db.engine).get_table_names()

        downgrade(revision="base")

        assert "inventory_items" not in inspect(db.engine).get_table_names()

        upgrade()

        assert "inventory_items" in inspect(db.engine).get_table_names()

def test_migration_enforces_positive_quantity(migration_app):
    """Verify migrated inventory rejects nonpositive quantities."""
    with migration_app.app_context():
        upgrade()

        with pytest.raises(IntegrityError):
            with db.engine.begin() as connection:
                connection.execute(
                    text("""
                        INSERT INTO inventory_items
                        (item_name, quantity, unit, storage_location,
                         created_at, updated_at, category, user_id)
                        VALUES
                        ('Milk', 0, 'liters', 'refrigerator',
                         CURRENT_TIMESTAMP, CURRENT_TIMESTAMP,
                         'Other','ef034ea724bf04cb3aa7716cfc05e6de')
                    """)
                )

def test_migration_records_revision(migration_app):
    """Verify Alembic records the applied migration revision."""
    with migration_app.app_context():
        upgrade()

        with db.engine.connect() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()

        assert revision == "67a1b2c3d4e5"

def test_rename_migration_preserves_rows(migration_app):
    with migration_app.app_context():
        upgrade(revision="b8f2b0f64084")

        with db.engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO inventory_items
                (name, quantity, unit, storage_location, created_at, updated_at)
                VALUES ('Milk', 1, 'liters', 'refrigerator',
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """))

        upgrade()  # to head

        with db.engine.connect() as conn:
            row = conn.execute(text(
                "SELECT id, item_name, category, user_id FROM inventory_items"
            )).one()

        assert row.item_name == "Milk"
        assert row.id is not None
        assert row.category == "Other"