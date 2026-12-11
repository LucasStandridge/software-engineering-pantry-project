from uuid import UUID
from flask import g
from backend.auth import require_auth

"""Inventory API Endpoints."""

from datetime import date
from decimal import Decimal, InvalidOperation
from sqlalchemy.exc import SQLAlchemyError
from flask import Blueprint, jsonify, request

from backend.extensions import db
from backend.models import InventoryItem
from backend.services.food_lifecycle import (
    record_lifecycle_event,
    get_lifecycle_history,
)
from backend.services.nutrition import (
    NutritionNotFound,
    NutritionUnavailable,
    lookup_nutrition,
    normalize_name,
)
from backend.services.expiration import (
    classify_expiration,
    summarize_expiration,
)

import re

inventory_bp = Blueprint(
    "inventory",
    __name__,
    url_prefix="/api/inventory",
)

def inventory_error(message):
    """Return a consistent inventory validation error."""
    return jsonify(error={
        "code": "bad_request",
        "message": message,
    }), 400

def validate_inventory_data(data, partial=False):
    """Validate and normalize inventory creation or update data."""
    if not isinstance(data, dict):
        return None, "Request body must be a JSON object"

    required_fields = ("name", "quantity", "unit", "storage_location", "category")
    allowed_fields = set(required_fields) | {"expiration_date"}

    if not partial:
        for field in required_fields:
            if field not in data:
                return None, f"Missing required field: {field}"

    if not data:
        return None, "Request body must contain inventory fields"

    unknown_fields = set(data) - allowed_fields
    if unknown_fields:
        return None, f"Unknown field: {sorted(unknown_fields)[0]}"

    cleaned = {}

    text_limits = {
        "name": 100,
        "unit": 20,
        "storage_location": 50,
        "category": 100,
    }

    for field, max_length in text_limits.items():
        if field not in data:
            continue

        value = data[field]

        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > max_length
        ):
            return None, f"Invalid value for {field}"

        cleaned[field] = value.strip()

    if "quantity" in data:
        try:
            if isinstance(data["quantity"], bool):
                raise ValueError

            quantity = Decimal(str(data["quantity"]))

            if not quantity.is_finite() or quantity <= 0:
                raise ValueError

            if (
                quantity.as_tuple().exponent < -2
                or quantity >= Decimal("100000000")
            ):
                raise ValueError

        except (InvalidOperation, ValueError, TypeError):
            return None, (
                "Quantity must be a positive number "
                "with at most two decimal places"
            )

        cleaned["quantity"] = quantity

    if "expiration_date" in data:
        value = data["expiration_date"]

        if value is None:
            cleaned["expiration_date"] = None
        else:
            if not isinstance(value, str) or not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}", value
            ):
                return None, "Expiration date must use YYYY-MM-DD format"

            try:
                cleaned["expiration_date"] = date.fromisoformat(value)
            except ValueError:
                return None, "Expiration date must use YYYY-MM-DD format"
    return cleaned, None

@inventory_bp.get("/expiration-summary")
@require_auth
def get_expiration_summary():
    """Summarize expiration statuses for stored inventory items."""
    items = db.session.execute(
        db.select(InventoryItem)
        .where(InventoryItem.user_id == g.user_id)
        .order_by(InventoryItem.item_id)
    ).scalars().all()

    today = date.today()

    summary = summarize_expiration(
        [{"expiration_date": item.expiration_date} for item in items],
        today=today,
    )

    summary["items"] = []

    for item in items:
        serialized = serialize_inventory_item(item)
        serialized["expiration_status"] = classify_expiration(
            item.expiration_date,
            today=today,
        )
        summary["items"].append(serialized)

    return jsonify(summary), 200

# Stop calling USDA for the rest of a request after this many failures in a row.
MAX_CONSECUTIVE_LOOKUP_FAILURES = 3


@inventory_bp.get("/nutrition")
@require_auth
def get_inventory_nutrition():
    """Return per-100g nutrition for the user's pantry items, matched by name."""
    items = db.session.execute(
        db.select(InventoryItem)
        .where(InventoryItem.user_id == g.user_id)
        .order_by(InventoryItem.item_id)
    ).scalars().all()

    no_nutrition = {"canonical_name": None, "nutrition": None}
    lookups = {}  # one lookup per distinct name
    failures_in_a_row = 0

    for item in items:
        key = normalize_name(item.name)

        if key in lookups:
            continue

        try:
            lookups[key] = {
                "status": "ok",
                **lookup_nutrition(
                    item.name,
                    use_network=(
                        failures_in_a_row < MAX_CONSECUTIVE_LOOKUP_FAILURES
                    ),
                ),
            }
            failures_in_a_row = 0
        except NutritionNotFound:
            lookups[key] = {"status": "not_found", **no_nutrition}
            failures_in_a_row = 0
        except NutritionUnavailable:
            lookups[key] = {"status": "unavailable", **no_nutrition}
            failures_in_a_row += 1

    response = jsonify(items=[
        {**serialize_inventory_item(item), **lookups[normalize_name(item.name)]}
        for item in items
    ])
    response.headers["Cache-Control"] = "private, no-store"

    return response, 200


@inventory_bp.get("")
@require_auth
def list_inventory():
    """Retrieve all inventory items from the database."""
    items = db.session.execute(
        db.select(InventoryItem)
        .where(InventoryItem.user_id == g.user_id)
        .order_by(InventoryItem.item_id)
    ).scalars().all()

    return jsonify(
        items=[serialize_inventory_item(item) for item in items]
    ), 200

@inventory_bp.get("/<int:item_id>")
@require_auth
def get_inventory_item(item_id):
    """Retrieve a single inventory item by ID."""
    item = db.session.execute(
        db.select(InventoryItem).where(
            InventoryItem.item_id == item_id,
            InventoryItem.user_id == g.user_id
        )
    ).scalar_one_or_none()

    if item is None:
        return jsonify(
            error={
                "code": "not_found",
                "message": "Inventory item not found",
            }
        ), 404

    return jsonify(item=serialize_inventory_item(item)), 200

@inventory_bp.post("")
@require_auth
def create_inventory_item():
    """Create and persist a new inventory item."""
    data = request.get_json(silent=True)

    cleaned, error = validate_inventory_data(data)

    if error:
        return inventory_error(error)

    item = InventoryItem(
        **cleaned,
        user_id=g.user_id
    )

    try:
        db.session.add(item)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise

    return jsonify(item=serialize_inventory_item(item)), 201

@inventory_bp.patch("/<int:item_id>")
@require_auth
def update_inventory_item(item_id):
    """Update selected fields of an existing inventory item."""
    item = db.session.execute(
        db.select(InventoryItem).where(
            InventoryItem.item_id == item_id,
            InventoryItem.user_id == g.user_id
        )
    ).scalar_one_or_none()

    if item is None:
        return jsonify(error={
            "code": "not_found",
            "message": "Inventory item not found",
        }), 404

    data = request.get_json(silent=True)

    cleaned, error = validate_inventory_data(data, partial=True)

    if error:
        return inventory_error(error)

    # Modify only the fields provided in the request.
    for field, value in cleaned.items():
        setattr(item, field, value)

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise

    return jsonify(item=serialize_inventory_item(item)), 200

@inventory_bp.post("/<int:item_id>/lifecycle")
@require_auth
def create_lifecycle_event(item_id):
    """Record consumption, waste, or an inventory correction."""

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return inventory_error("Request body must be a JSON object")

    if set(data) != {"event_type", "quantity"}:
        return inventory_error(
            "Provide event_type and quantity"
        )

    if data["quantity"] is None:
        return inventory_error("Quantity is required")

    try:
        result = record_lifecycle_event(
            g.user_id,
            item_id,
            data["event_type"],
            data["quantity"],
        )
    except ValueError as err:
        return inventory_error(str(err))
    except KeyError:
        return jsonify(error={
            "code": "not_found",
            "message": "Inventory item not found",
        }), 404

    return jsonify(result), 201


@inventory_bp.get("/lifecycle")
@require_auth
def list_lifecycle_events():
    """Return the authenticated user's food lifecycle history."""

    try:
        limit = int(request.args.get("limit", "100"))
        offset = int(request.args.get("offset", "0"))

        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError

    except ValueError:
        return inventory_error("Invalid pagination parameters")

    return jsonify(
        get_lifecycle_history(g.user_id, limit, offset)
    ), 200


@inventory_bp.delete("/<int:item_id>")
@require_auth
def delete_inventory_item(item_id):
    """Remove inventory as a correction, not as food waste."""

    try:
        record_lifecycle_event(
            g.user_id,
            item_id,
            "correction",
        )
    except KeyError:
        return jsonify(error={
            "code": "not_found",
            "message": "Inventory item not found",
        }), 404

    return "", 204


def serialize_inventory_item(item):
    """Convert an InventoryItem model into a JSON-compatible dictionary."""
    return {
        "item_id": item.item_id,
        "name": item.name,
        "quantity": float(item.quantity),
        "unit": item.unit,
        "category": item.category,
        "storage_location": item.storage_location,
        "expiration_date": (
            item.expiration_date.isoformat()
            if item.expiration_date else None
        ),
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }