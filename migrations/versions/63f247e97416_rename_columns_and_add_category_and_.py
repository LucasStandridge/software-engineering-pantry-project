"""rename columns and add category and user_id

Revision ID: 63f247e97416
Revises: b8f2b0f64084
Create Date: 2026-12-07 11:43:33.236308

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '63f247e97416'
down_revision = 'b8f2b0f64084'
branch_labels = None
depends_on = None


def upgrade():
    """Copies the table, then alter the columns. Also """
    with op.batch_alter_table("inventory_items", recreate="always") as batch_op:
        batch_op.alter_column("item_id", new_column_name="id",
                              existing_type=sa.Integer(), existing_nullable=False)
        batch_op.alter_column("name", new_column_name="item_name",
                              existing_type=sa.String(100), existing_nullable=False)
        batch_op.add_column(sa.Column("category", sa.String(), nullable=False,
                                      server_default="Other"))
        batch_op.add_column(sa.Column("user_id", sa.Uuid(), nullable=False,
                                      server_default="0" * 32))


def downgrade():
    with op.batch_alter_table("inventory_items", recreate="always") as batch_op:
        batch_op.drop_column("user_id")
        batch_op.drop_column("category")
        batch_op.alter_column("item_name", new_column_name="name",
                              existing_type=sa.String(100), existing_nullable=False)
        batch_op.alter_column("id", new_column_name="item_id",
                              existing_type=sa.Integer(), existing_nullable=False)