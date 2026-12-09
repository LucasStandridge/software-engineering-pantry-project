"""Security and persistence tests for authenticated grocery lists."""

import pytest

from backend.app import create_app
from backend.extensions import db
from backend.models import GroceryItem, InventoryItem


USER_A = {"Authorization": "Bearer token-a"}
USER_B = {"Authorization": "Bearer token-b"}


@pytest.fixture
def app(tmp_path):
    application = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI":
            f"sqlite:///{tmp_path / 'grocery_test.db'}",
        "SUPABASE_URL": "http://supabase.test",
        "SUPABASE_PUBLISHABLE_KEY": "test-key",
    })

    with application.app_context():
        db.create_all()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def add_item(client, name, headers=USER_A):
    response = client.post(
        "/api/items",
        json={"name": name},
        headers=headers,
    )

    assert response.status_code in (200, 201)
    return response.get_json()["item"]


def groceries(client, headers=USER_A):
    response = client.get("/api/items", headers=headers)
    assert response.status_code == 200
    return response.get_json()["items"]


def inventory(client, headers=USER_A):
    response = client.get("/api/inventory", headers=headers)
    assert response.status_code == 200
    return response.get_json()["items"]


@pytest.mark.parametrize("method,url", [
    ("GET", "/api/items"),
    ("POST", "/api/items"),
    ("POST", "/api/items/example/increment"),
    ("POST", "/api/items/example/decrement"),
    ("POST", "/api/items/example/toggle-checked"),
    ("PATCH", "/api/items/example/storage-location"),
    ("DELETE", "/api/items/example/delete"),
    ("POST", "/api/items/complete"),
])
@pytest.mark.parametrize("headers", [
    {},
    {"Authorization": "Bearer invalid-token"},
])
def test_grocery_routes_require_authentication(
    client, method, url, headers
):
    response = client.open(
        url,
        method=method,
        headers=headers,
    )

    assert response.status_code == 401


def test_users_have_independent_grocery_lists(client):
    add_item(client, "Milk", USER_A)
    add_item(client, "Bread", USER_B)

    assert [i["name"] for i in groceries(client, USER_A)] == [
        "Milk"
    ]

    assert [i["name"] for i in groceries(client, USER_B)] == [
        "Bread"
    ]


def test_duplicate_names_are_scoped_to_user(client):
    first = add_item(client, "Milk", USER_A)
    second = add_item(client, " milk ", USER_A)
    third = add_item(client, "Milk", USER_B)

    assert first["id"] == second["id"]
    assert second["quantity"] == 2
    assert third["id"] != first["id"]
    assert third["quantity"] == 1


@pytest.mark.parametrize("method,operation", [
    ("POST", "increment"),
    ("POST", "decrement"),
    ("POST", "toggle-checked"),
    ("PATCH", "storage-location"),
    ("DELETE", "delete"),
])
def test_cannot_modify_another_users_items(
    client, method, operation
):
    item = add_item(client, "Milk", USER_A)

    response = client.open(
        f"/api/items/{item['id']}/{operation}",
        method=method,
        headers=USER_B,
        json={"location": "freezer"},
    )

    assert response.status_code == 404
    assert groceries(client, USER_A) == [item]


def test_grocery_items_survive_application_restart(app, client):
    item = add_item(client, "Persistent Milk")

    restarted_app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI":
            app.config["SQLALCHEMY_DATABASE_URI"],
        "SUPABASE_URL": "http://supabase.test",
        "SUPABASE_PUBLISHABLE_KEY": "test-key",
    })

    restarted_client = restarted_app.test_client()

    assert groceries(restarted_client) == [item]


def test_complete_list_transfers_only_checked_items(client):
    milk = add_item(client, "Milk")
    bread = add_item(client, "Bread")

    response = client.post(
        f"/api/items/{milk['id']}/toggle-checked",
        headers=USER_A,
    )
    assert response.status_code == 200

    response = client.post(
        "/api/items/complete",
        headers=USER_A,
    )

    assert response.status_code == 200
    assert response.get_json()["transferred"] == 1

    assert groceries(client) == [bread]
    assert [i["name"] for i in inventory(client)] == ["Milk"]


def test_transfer_does_not_affect_other_users(client):
    item = add_item(client, "Private Milk", USER_A)

    client.post(
        f"/api/items/{item['id']}/toggle-checked",
        headers=USER_A,
    )

    response = client.post(
        "/api/items/complete",
        headers=USER_B,
    )

    assert response.status_code == 200
    assert response.get_json()["transferred"] == 0
    assert len(groceries(client, USER_A)) == 1
    assert inventory(client, USER_B) == []


def test_repeated_transfer_does_not_duplicate_inventory(client):
    item = add_item(client, "Milk")

    client.post(
        f"/api/items/{item['id']}/toggle-checked",
        headers=USER_A,
    )

    first = client.post(
        "/api/items/complete", headers=USER_A
    )
    second = client.post(
        "/api/items/complete", headers=USER_A
    )

    assert first.get_json()["transferred"] == 1
    assert second.get_json()["transferred"] == 0
    assert len(inventory(client)) == 1


def test_invalid_transfer_rolls_back_entire_operation(
    app, client
):
    first = add_item(client, "Milk")
    second = add_item(client, "Bread")

    for item in (first, second):
        response = client.post(
            f"/api/items/{item['id']}/toggle-checked",
            headers=USER_A,
        )
        assert response.status_code == 200

    # Corrupt the last item in transfer order to exercise rollback
    # after the first item has already been processed.
    last_id = max(first["id"], second["id"])

    with app.app_context():
        item = db.session.get(GroceryItem, last_id)
        item.storage_location = "invalid-location"
        db.session.commit()

    response = client.post(
        "/api/items/complete",
        headers=USER_A,
    )

    assert response.status_code == 400
    assert len(groceries(client)) == 2
    assert inventory(client) == []

    with app.app_context():
        assert db.session.query(GroceryItem).count() == 2
        assert db.session.query(InventoryItem).count() == 0
