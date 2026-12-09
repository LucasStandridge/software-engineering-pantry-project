"""Persistent history of food consumption, waste and corrections."""

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint

from backend.extensions import db


class FoodLifecycleEvent(db.Model):
    __tablename__ = "food_lifecycle_events"

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_lifecycle_quantity_positive",
        ),
        CheckConstraint(
            "event_type IN ('consumed', 'wasted', 'correction')",
            name="ck_lifecycle_event_type",
        ),
        db.Index(
            "ix_lifecycle_user_occurred_at",
            "user_id",
            "occurred_at",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Uuid(as_uuid=True), nullable=False)

    # Historical reference intentionally has no foreign key.
    inventory_item_id = db.Column(db.Integer, nullable=False)

    name = db.Column(db.String(100), nullable=False)
    event_type = db.Column(db.String(20), nullable=False)
    quantity = db.Column(db.Numeric(10, 2), nullable=False)
    unit = db.Column(db.String(20), nullable=False)
    category = db.Column(db.String, nullable=False)
    storage_location = db.Column(db.String(50), nullable=False)
    expiration_date = db.Column(db.Date, nullable=True)

    occurred_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def read_information(self):
        return {
            "id": self.id,
            "inventory_item_id": self.inventory_item_id,
            "name": self.name,
            "event_type": self.event_type,
            "quantity": float(self.quantity),
            "unit": self.unit,
            "category": self.category,
            "storage_location": self.storage_location,
            "expiration_date": (
                self.expiration_date.isoformat()
                if self.expiration_date else None
            ),
            "occurred_at": self.occurred_at.isoformat(),
        }
