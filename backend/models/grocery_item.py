"""Persistent, user-owned grocery list items."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, UniqueConstraint

from backend.extensions import db


class GroceryItem(db.Model):
    __tablename__ = "grocery_items"

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_grocery_quantity_positive",
        ),
        UniqueConstraint(
            "user_id",
            "normalized_name",
            name="uq_grocery_user_name",
        ),
    )

    id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    user_id = db.Column(
        db.Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    name = db.Column(db.String(100), nullable=False)
    normalized_name = db.Column(db.Text, nullable=False)
    data = db.Column(db.JSON, nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    storage_location = db.Column(
        db.JSON,
        nullable=False,
        default="Refrigerator",
    )
    checked_off = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def read_information(self):
        """Preserve the existing grocery API response structure."""
        from copy import deepcopy

        return {
            "id": self.id,
            "name": self.name,
            "data": deepcopy(self.data),
            "quantity": self.quantity,
            "storage_location": deepcopy(self.storage_location),
            "checked_off": self.checked_off,
        }
