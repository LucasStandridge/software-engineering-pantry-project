"""Create food lifecycle events table.

Revision ID: 68a1b2c3d4e5
Revises: 67a1b2c3d4e5
"""

from alembic import op
import sqlalchemy as sa


revision = "68a1b2c3d4e5"
down_revision = "67a1b2c3d4e5"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "food_lifecycle_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("inventory_item_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("event_type", sa.String(20), nullable=False),
        sa.Column("quantity", sa.Numeric(10, 2), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("storage_location", sa.String(50), nullable=False),
        sa.Column("expiration_date", sa.Date(), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_lifecycle_quantity_positive",
        ),
        sa.CheckConstraint(
            "event_type IN ('consumed', 'wasted', 'correction')",
            name="ck_lifecycle_event_type",
        ),
    )

    op.create_index(
        "ix_lifecycle_user_occurred_at",
        "food_lifecycle_events",
        ["user_id", "occurred_at"],
    )


def downgrade():
    op.drop_index(
        "ix_lifecycle_user_occurred_at",
        table_name="food_lifecycle_events",
    )
    op.drop_table("food_lifecycle_events")
