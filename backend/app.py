from flask import Flask, jsonify, request, g
from dotenv import load_dotenv

from backend.config import Config
from backend.extensions import db, migrate
from backend.auth import require_auth
from backend.services.grocery_list import PersistentGroceryList
from backend.errors import register_error_handlers
from backend.routes.food_search import food_search_bp
from backend.routes.inventory import inventory_bp
from backend.routes.sustainability import sustainability_bp

def create_app(test_config = None):
    """Create and configure the application."""
    from pathlib import Path

    load_dotenv(Path(__file__).resolve().parent / ".env.local")
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config is not None:
        app.config.update(test_config)

    # Initialize database and migration support
    db.init_app(app)
    migrate.init_app(app, db)

    # Register the db models for SQLAlchemy and migrations
    from backend import models

    # Register existing error handlers
    register_error_handlers(app)

    app.register_blueprint(food_search_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(sustainability_bp)

    # Resolve grocery storage independently for each authenticated request.
    def grocery_list():
        return PersistentGroceryList(g.user_id)
    MAX_NAME_LENGTH = 100
    @app.route("/api/health")
    def health():
            return jsonify(status="ok")

    @app.post("/api/items/complete")
    @require_auth
    def complete_grocery_list():
        """Atomically move checked grocery items into the pantry."""
        try:
            transferred = grocery_list().complete_list()
        except ValueError as err:
            return jsonify(error=str(err)), 400

        return jsonify(transferred=transferred), 200

    @app.get("/api/items")
    @require_auth
    def list_items():
        """Returns all items in the grocery list inside of an object.
        This allows fields to be added later"""

        return jsonify(items=grocery_list().read_all_items())


    @app.post("/api/items")
    @require_auth
    def create_item():
        """Passes name as data stub to add_item(). Which either adds an item or increments an existing quantity
        (see GrocerList for documentation)
        Returns 201 if the item is new and 200 if it was a dupe
        Takes JSON object with name string, returns {item = {...} on success and {error = ".."} on 400}
        JSON objects with name > 100 characters are rejected
        Returns 400 on failure of providing a clean name (see GroceryList for documentation of clean_name())
        """

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Request body must be a JSON object"), 400

        name = body.get("name")
        if not isinstance(name, str) or len(name) > MAX_NAME_LENGTH:
            return jsonify(
                error=f"'name' must be text of at most {MAX_NAME_LENGTH} characters"
            ), 400

        try:
            # Use selected USDA food data when provided
            # Preserve existing behavior for manual grocery entries
            food_data = body.get("data", name)

            if isinstance(food_data, dict):
                fdc_id = food_data.get("fdc_id")

                if type(fdc_id) is not int or fdc_id <= 0:
                    raise ValueError("USDA food data must contain a valid fdc_id")

            created, item_id = grocery_list().add_item(name, food_data)
        except ValueError as err:
            return jsonify(error=str(err)), 400
        return (
            jsonify(item=grocery_list().read_item_by_id(item_id), created=created),
            (201 if created else 200),
        )

    @app.post("/api/items/<item_id>/decrement")
    @require_auth
    def decrement_item_route(item_id):
        try:
            new_quantity = grocery_list().decrement_item(item_id)
        except KeyError:
            return jsonify(error="Item not found"), 404
        return (jsonify( quantity=new_quantity), 200)

    @app.post("/api/items/<item_id>/increment")
    @require_auth
    def increment_item_route(item_id):
        try:
            new_quantity = grocery_list().increment_item(item_id)
        except KeyError:
            return jsonify(error="Item not found"), 404
        return (jsonify(quantity = new_quantity), 200)

    @app.post("/api/items/<item_id>/toggle-checked")
    @require_auth
    def toggle_item_checked_route(item_id):
        try:
            new_status = grocery_list().toggle_item(item_id)
        except KeyError:
            return jsonify(error = "Item not found"), 404
        return (jsonify(checked_off = new_status), 200)

    @app.patch("/api/items/<item_id>/storage-location")
    @require_auth
    def update_item_storage_location(item_id):
        body = request.get_json(silent=True)
        try: 
            new_location = grocery_list().update_item_storage_location(item_id, body)
        except ValueError as err:
            return jsonify(error=str(err)), 400
        except KeyError:
            return jsonify(error = "Item not found"), 404
        return (jsonify(storage_location = new_location), 200)
    
    @app.delete("/api/items/<item_id>/delete")
    @require_auth
    def remove_item_route(item_id):
        try:
            grocery_list().remove_item(item_id)
        except KeyError:
            return jsonify(error="Item not found"), 404

        return "", 204
    return app