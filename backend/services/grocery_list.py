"""Database-backed grocery lists with enforced user ownership."""

from sqlalchemy.exc import IntegrityError

from backend.extensions import db
from backend.GroceryList import clean_name
from backend.models.grocery_item import GroceryItem
from backend.models.inventory_item import InventoryItem


class PersistentGroceryList:
    """Preserve grocery list behavior using user-owned database records."""

    def __init__(self, user_id):
        if user_id is None:
            raise ValueError("An authenticated user is required")
        self.user_id = user_id

    def _query(self):
        return db.select(GroceryItem).where(
            GroceryItem.user_id == self.user_id
        )

    def _get_item(self, item_id):
        item = db.session.execute(
            self._query()
            .where(GroceryItem.id == item_id)
            .with_for_update()
        ).scalar_one_or_none()

        if item is None:
            raise KeyError("ID not found")

        return item

    def _find_duplicate(self, normalized_name):
        return db.session.execute(
            self._query()
            .where(GroceryItem.normalized_name == normalized_name)
            .with_for_update()
        ).scalar_one_or_none()

    def add_item(self, name, data):
        if not isinstance(name, str):
            raise ValueError("Name must be text")

        cleaned_name = clean_name(name)

        if not cleaned_name or len(cleaned_name) > 100:
            raise ValueError("Invalid item name")

        if data is None:
            raise ValueError("Not valid data structure")

        normalized_name = cleaned_name.casefold()
        existing = self._find_duplicate(normalized_name)

        if existing is not None:
            existing.quantity += 1
            item_id = existing.id
            db.session.commit()
            return False, item_id

        item = GroceryItem(
            user_id=self.user_id,
            name=cleaned_name,
            normalized_name=normalized_name,
            data=data,
        )

        db.session.add(item)

        try:
            db.session.flush()
            item_id = item.id
            db.session.commit()
            return True, item_id
        except IntegrityError:
            db.session.rollback()

            # Another request may have inserted the same item.
            existing = self._find_duplicate(normalized_name)

            if existing is None:
                raise

            existing.quantity += 1
            item_id = existing.id
            db.session.commit()
            return False, item_id

    def increment_item(self, item_id):
        item = self._get_item(item_id)
        item.quantity += 1
        quantity = item.quantity
        db.session.commit()
        return quantity

    def decrement_item(self, item_id):
        item = self._get_item(item_id)

        if item.quantity == 1:
            db.session.delete(item)
            quantity = 0
        else:
            item.quantity -= 1
            quantity = item.quantity

        db.session.commit()
        return quantity

    def remove_item(self, item_id):
        item = self._get_item(item_id)
        db.session.delete(item)
        db.session.commit()

    def toggle_item(self, item_id):
        item = self._get_item(item_id)
        item.checked_off = not item.checked_off
        checked_off = item.checked_off
        db.session.commit()
        return checked_off

    def update_item_storage_location(self, item_id, new_location):
        item = self._get_item(item_id)

        if isinstance(new_location, dict):
            location = new_location.get("location")
        else:
            location = new_location

        if not isinstance(location, str):
            raise ValueError("Invalid storage location")

        location = location.strip()

        if not location or len(location) > 50:
            raise ValueError("Invalid storage location")

        item.storage_location = new_location
        db.session.commit()
        return new_location

    def read_all_items(self):
        items = db.session.execute(
            self._query().order_by(
                GroceryItem.created_at,
                GroceryItem.id,
            )
        ).scalars().all()

        return [item.read_information() for item in items]

    def read_item_by_id(self, item_id):
        return self._get_item(item_id).read_information()


    def complete_list(self):
        """Atomically transfer checked grocery items into user-owned inventory."""
        from backend.routes.inventory import validate_inventory_data

        try:
            items = db.session.execute(
                self._query()
                .where(GroceryItem.checked_off.is_(True))
                .order_by(GroceryItem.id)
                .with_for_update()
            ).scalars().all()

            storage_locations = {
                "refrigerator": "Fridge",
                "fridge": "Fridge",
                "freezer": "Freezer",
                "pantry": "Dry Pantry",
                "dry pantry": "Dry Pantry",
            }

            transferred = 0

            for item in items:
                location = item.storage_location

                if isinstance(location, dict):
                    location = location.get("location")

                location = storage_locations.get(
                    str(location).strip().casefold()
                )

                if location is None:
                    raise ValueError("Invalid grocery storage location")

                category = "Other"

                if isinstance(item.data, dict):
                    candidate = item.data.get("food_category")

                    if isinstance(candidate, str) and candidate.strip():
                        category = candidate.strip()

                cleaned, error = validate_inventory_data({
                    "name": item.name,
                    "quantity": item.quantity,
                    "unit": "each",
                    "storage_location": location,
                    "category": category,
                })

                if error:
                    raise ValueError(error)

                inventory_item = InventoryItem(
                    **cleaned,
                    user_id=self.user_id,
                )

                db.session.add(inventory_item)
                db.session.delete(item)
                transferred += 1

            db.session.commit()
            return transferred

        except Exception:
            db.session.rollback()
            raise
