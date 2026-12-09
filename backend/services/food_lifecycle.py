"""Transactional food lifecycle operations."""

from decimal import Decimal, InvalidOperation

from backend.extensions import db
from backend.models import FoodLifecycleEvent, InventoryItem


EVENT_TYPES = frozenset({
    "consumed",
    "wasted",
    "correction",
})


def validate_lifecycle_quantity(value):
    """Validate quantities using inventory-compatible precision."""
    try:
        if isinstance(value, bool):
            raise ValueError

        quantity = Decimal(str(value))

        if (
            not quantity.is_finite()
            or quantity <= 0
            or quantity >= Decimal("100000000")
            or quantity.as_tuple().exponent < -2
        ):
            raise ValueError

    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(
            "Quantity must be positive with at most two decimal places"
        ) from None

    return quantity


def record_lifecycle_event(
    user_id, item_id, event_type, quantity=None
):
    """Record an event and reduce inventory in one transaction."""

    if not isinstance(event_type, str) or event_type not in EVENT_TYPES:
        raise ValueError("Invalid lifecycle event type")

    try:
        item = db.session.execute(
            db.select(InventoryItem)
            .where(
                InventoryItem.item_id == item_id,
                InventoryItem.user_id == user_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if item is None:
            raise KeyError("Inventory item not found")

        removed = (
            item.quantity
            if quantity is None
            else validate_lifecycle_quantity(quantity)
        )

        if removed > item.quantity:
            raise ValueError(
                "Quantity exceeds available inventory"
            )

        event = FoodLifecycleEvent(
            user_id=user_id,
            inventory_item_id=item.item_id,
            name=item.name,
            event_type=event_type,
            quantity=removed,
            unit=item.unit,
            category=item.category,
            storage_location=item.storage_location,
            expiration_date=item.expiration_date,
        )

        remaining = item.quantity - removed

        db.session.add(event)

        if remaining == 0:
            db.session.delete(item)
        else:
            item.quantity = remaining

        db.session.flush()

        result = {
            "event": event.read_information(),
            "remaining_quantity": float(remaining),
            "item_removed": remaining == 0,
        }

        db.session.commit()
        return result

    except Exception:
        db.session.rollback()
        raise


def get_lifecycle_history(user_id, limit=100, offset=0):
    """Return paginated history belonging to one authenticated user."""

    query = (
        db.select(FoodLifecycleEvent)
        .where(FoodLifecycleEvent.user_id == user_id)
        .order_by(
            FoodLifecycleEvent.occurred_at.desc(),
            FoodLifecycleEvent.id.desc(),
        )
        .offset(offset)
        .limit(limit + 1)
    )

    events = db.session.execute(query).scalars().all()

    return {
        "events": [
            event.read_information()
            for event in events[:limit]
        ],
        "limit": limit,
        "offset": offset,
        "has_more": len(events) > limit,
    }
