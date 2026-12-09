"""Create persistent user-owned grocery items.

Revision ID: 67a1b2c3d4e5
Revises: 63f247e97416
"""

from alembic import op
import sqlalchemy as sa

revision = "67a1b2c3d4e5"
down_revision = "63f247e97416"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "grocery_items",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("normalized_name", sa.Text(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("storage_location", sa.JSON(), nullable=False),
        sa.Column("checked_off", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_grocery_quantity_positive",
        ),
        sa.UniqueConstraint(
            "user_id",
            "normalized_name",
            name="uq_grocery_user_name",
        ),
    )

    op.create_index(
        "ix_grocery_items_user_id",
        "grocery_items",
        ["user_id"],
    )


def downgrade():
    op.drop_index(
        "ix_grocery_items_user_id",
        table_name="grocery_items",
    )
    op.drop_table("grocery_items")
