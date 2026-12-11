"""Tests for GET /api/inventory/nutrition (the nutrition dashboard data)."""

from unittest.mock import patch

import pytest

from backend.app import create_app
from backend.extensions import db
from backend.services import nutrition
from backend.services.nutrition import NutritionNotFound, NutritionUnavailable

USER_A = {"Authorization": "Bearer token-a"}
USER_B = {"Authorization": "Bearer token-b"}

CHEESE = {
    "canonical_name": "AMERICAN CHEESE",
    "nutrition": {
        "calories": 368.0,
        "protein": 21.05,
        "total_sugars": 0.0,
        "carbohydrates": 5.26,
        "fat": 31.58,
    },
}

LOOKUP = "backend.routes.inventory.lookup_nutrition"


@pytest.fixture
def client(tmp_path):
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'nutrition_dash.db'}",
        "SUPABASE_URL": "http://supabase.test",
        "SUPABASE_PUBLISHABLE_KEY": "test-key",
    })

    with app.app_context():
        db.create_all()

    yield app.test_client()

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture(autouse=True)
def fresh_cache():
    nutrition.clear_cache()
    yield
    nutrition.clear_cache()


def add_item(client, name, headers=USER_A, **overrides):
    body = {
        "name": name,
        "quantity": 1,
        "unit": "each",
        "storage_location": "Fridge",
        "category": "Dairy",
        **overrides,
    }
    response = client.post("/api/inventory", json=body, headers=headers)
    assert response.status_code == 201
    return response.get_json()["item"]


def test_requires_authentication(client):
    response = client.get("/api/inventory/nutrition")

    assert response.status_code == 401


def test_empty_pantry(client):
    response = client.get("/api/inventory/nutrition", headers=USER_A)

    assert response.status_code == 200
    assert response.get_json() == {"items": []}
    assert response.headers["Cache-Control"] == "private, no-store"


@patch(LOOKUP)
def test_returns_nutrition_for_each_item(mock_lookup, client):
    mock_lookup.return_value = CHEESE
    add_item(client, "American Cheese")

    response = client.get("/api/inventory/nutrition", headers=USER_A)

    [item] = response.get_json()["items"]
    assert item["name"] == "American Cheese"
    assert item["status"] == "ok"
    assert item["canonical_name"] == "AMERICAN CHEESE"
    assert item["nutrition"] == CHEESE["nutrition"]
    # Regular inventory fields are included too.
    assert item["quantity"] == 1.0
    assert item["unit"] == "each"
    assert "item_id" in item


@patch(LOOKUP)
def test_duplicate_names_are_looked_up_once(mock_lookup, client):
    mock_lookup.return_value = CHEESE
    add_item(client, "American Cheese")
    add_item(client, "american  cheese", storage_location="Freezer")

    items = client.get("/api/inventory/nutrition", headers=USER_A).get_json()["items"]

    assert len(items) == 2
    assert all(item["status"] == "ok" for item in items)
    assert mock_lookup.call_count == 1


@patch(LOOKUP)
def test_reports_not_found_and_unavailable_per_item(mock_lookup, client):
    def fake(name, use_network=True):
        if name == "Cheese":
            return CHEESE
        if name == "Mystery":
            raise NutritionNotFound("none")
        raise NutritionUnavailable("down")

    mock_lookup.side_effect = fake
    add_item(client, "Cheese")
    add_item(client, "Mystery")
    add_item(client, "Flaky")

    items = client.get("/api/inventory/nutrition", headers=USER_A).get_json()["items"]
    by_name = {item["name"]: item for item in items}

    assert by_name["Cheese"]["status"] == "ok"
    assert by_name["Mystery"]["status"] == "not_found"
    assert by_name["Mystery"]["nutrition"] is None
    assert by_name["Flaky"]["status"] == "unavailable"
    assert by_name["Flaky"]["canonical_name"] is None


@patch(LOOKUP)
def test_stops_calling_usda_after_repeated_failures(mock_lookup, client):
    network_flags = []

    def fake(name, use_network=True):
        network_flags.append(use_network)
        raise NutritionUnavailable("down")

    mock_lookup.side_effect = fake

    for index in range(5):
        add_item(client, f"Item {index}")

    items = client.get("/api/inventory/nutrition", headers=USER_A).get_json()["items"]

    assert all(item["status"] == "unavailable" for item in items)
    # First three lookups use the network; the rest only try the cache.
    assert network_flags == [True, True, True, False, False]


@patch(LOOKUP)
def test_a_success_resets_the_failure_count(mock_lookup, client):
    network_flags = []

    def fake(name, use_network=True):
        network_flags.append(use_network)
        if name == "Cheese":
            return CHEESE
        raise NutritionUnavailable("down")

    mock_lookup.side_effect = fake
    add_item(client, "A1")
    add_item(client, "A2")
    add_item(client, "Cheese")
    add_item(client, "A3")
    add_item(client, "A4")

    client.get("/api/inventory/nutrition", headers=USER_A)

    assert network_flags == [True] * 5


@patch(LOOKUP)
def test_users_only_see_their_own_items(mock_lookup, client):
    mock_lookup.return_value = CHEESE
    add_item(client, "Alice Cheese", headers=USER_A)
    add_item(client, "Bob Cheese", headers=USER_B)

    items = client.get("/api/inventory/nutrition", headers=USER_A).get_json()["items"]

    assert [item["name"] for item in items] == ["Alice Cheese"]