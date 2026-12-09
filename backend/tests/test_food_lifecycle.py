"""Regression tests for transactional food lifecycle tracking."""

import pytest
from sqlalchemy.exc import SQLAlchemyError

from backend.app import create_app
from backend.extensions import db
from backend.models import FoodLifecycleEvent, InventoryItem


USER_A = {"Authorization": "Bearer token-a"}
USER_B = {"Authorization": "Bearer token-b"}


@pytest.fixture
def app(tmp_path):
    application = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI":
            f"sqlite:///{tmp_path / 'lifecycle.db'}",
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


def add_inventory(client, headers=USER_A, **overrides):
    payload = {
        "name": "Apples",
        "quantity": 6,
        "unit": "each",
        "storage_location": "Dry Pantry",
        "category": "Produce",
        "expiration_date": "2026-12-20",
    }
    payload.update(overrides)

    response = client.post(
        "/api/inventory",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201
    return response.get_json()["item"]


def record(client, item_id, event_type, quantity, headers=USER_A):
    return client.post(
        f"/api/inventory/{item_id}/lifecycle",
        json={
            "event_type": event_type,
            "quantity": quantity,
        },
        headers=headers,
    )


def history(client, headers=USER_A, query=""):
    response = client.get(
        f"/api/inventory/lifecycle{query}",
        headers=headers,
    )

    assert response.status_code == 200
    return response.get_json()


def inventory(client, headers=USER_A):
    response = client.get(
        "/api/inventory",
        headers=headers,
    )

    assert response.status_code == 200
    return response.get_json()["items"]


@pytest.mark.parametrize("event_type", [
    "consumed", "wasted", "correction",
])
def test_partial_removal(client, event_type):
    item = add_inventory(client)

    response = record(
        client, item["item_id"], event_type, 2
    )

    assert response.status_code == 201

    result = response.get_json()

    assert result["remaining_quantity"] == 4
    assert result["item_removed"] is False
    assert result["event"]["event_type"] == event_type
    assert result["event"]["quantity"] == 2
    assert inventory(client)[0]["quantity"] == 4
    assert len(history(client)["events"]) == 1


@pytest.mark.parametrize("event_type", [
    "consumed", "wasted", "correction",
])
def test_complete_removal_preserves_history(client, event_type):
    item = add_inventory(client)

    response = record(
        client, item["item_id"], event_type, 6
    )

    assert response.status_code == 201
    assert response.get_json()["item_removed"] is True
    assert inventory(client) == []

    event = history(client)["events"][0]

    assert event["name"] == "Apples"
    assert event["quantity"] == 6
    assert event["unit"] == "each"
    assert event["category"] == "Produce"
    assert event["expiration_date"] == "2026-12-20"
    assert event["inventory_item_id"] == item["item_id"]


@pytest.mark.parametrize("quantity", [
    0, -1, 7, True, None, "abc",
    "NaN", "Infinity", "0.001",
    "100000000",
])
def test_invalid_quantities_do_not_change_inventory(
    client, quantity
):
    item = add_inventory(client)

    response = record(
        client, item["item_id"], "consumed", quantity
    )

    assert response.status_code == 400
    assert inventory(client)[0]["quantity"] == 6
    assert history(client)["events"] == []


@pytest.mark.parametrize("event_type", [
    "unknown", "", None, [],
])
def test_invalid_event_types(client, event_type):
    item = add_inventory(client)

    response = record(
        client, item["item_id"], event_type, 1
    )

    assert response.status_code == 400
    assert history(client)["events"] == []
    assert inventory(client)[0]["quantity"] == 6


def test_fractional_quantity(client):
    item = add_inventory(
        client, quantity=2.5, unit="lbs"
    )

    response = record(
        client, item["item_id"], "consumed", "0.75"
    )

    assert response.status_code == 201
    assert response.get_json()["remaining_quantity"] == 1.75
    assert inventory(client)[0]["quantity"] == 1.75


@pytest.mark.parametrize("headers", [
    {},
    {"Authorization": "Bearer invalid-token"},
])
def test_lifecycle_requires_authentication(client, headers):
    item = add_inventory(client)

    assert record(
        client, item["item_id"], "wasted", 1, headers
    ).status_code == 401

    assert client.get(
        "/api/inventory/lifecycle",
        headers=headers,
    ).status_code == 401


def test_cannot_modify_another_users_inventory(client):
    item = add_inventory(client)

    response = record(
        client, item["item_id"], "wasted", 1, USER_B
    )

    assert response.status_code == 404
    assert inventory(client)[0]["quantity"] == 6
    assert history(client)["events"] == []
    assert history(client, USER_B)["events"] == []


def test_history_is_private(client):
    first = add_inventory(client, USER_A)
    second = add_inventory(
        client, USER_B, name="Milk"
    )

    assert record(
        client, first["item_id"], "consumed", 1, USER_A
    ).status_code == 201

    assert record(
        client, second["item_id"], "wasted", 1, USER_B
    ).status_code == 201

    assert [
        event["name"]
        for event in history(client, USER_A)["events"]
    ] == ["Apples"]

    assert [
        event["name"]
        for event in history(client, USER_B)["events"]
    ] == ["Milk"]


def test_delete_records_correction(client):
    item = add_inventory(client)

    response = client.delete(
        f"/api/inventory/{item['item_id']}",
        headers=USER_A,
    )

    assert response.status_code == 204
    assert inventory(client) == []

    event = history(client)["events"][0]
    assert event["event_type"] == "correction"
    assert event["quantity"] == 6


def test_full_removal_cannot_be_repeated(client):
    item = add_inventory(client)

    first = record(
        client, item["item_id"], "consumed", 6
    )
    second = record(
        client, item["item_id"], "consumed", 6
    )

    assert first.status_code == 201
    assert second.status_code == 404
    assert len(history(client)["events"]) == 1


def test_history_survives_application_restart(app, client):
    item = add_inventory(client)

    assert record(
        client, item["item_id"], "consumed", 6
    ).status_code == 201

    restarted = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI":
            app.config["SQLALCHEMY_DATABASE_URI"],
        "SUPABASE_URL": "http://supabase.test",
        "SUPABASE_PUBLISHABLE_KEY": "test-key",
    })

    events = history(restarted.test_client())["events"]

    assert len(events) == 1
    assert events[0]["quantity"] == 6


def test_history_pagination(client):
    item = add_inventory(client)

    for _ in range(3):
        assert record(
            client, item["item_id"], "consumed", 1
        ).status_code == 201

    first = history(client, query="?limit=2")
    second = history(client, query="?limit=2&offset=2")

    assert len(first["events"]) == 2
    assert first["has_more"] is True

    assert len(second["events"]) == 1
    assert second["has_more"] is False

    assert first["events"][0]["id"] > second["events"][0]["id"]


@pytest.mark.parametrize("query", [
    "?limit=0",
    "?limit=101",
    "?limit=abc",
    "?offset=-1",
    "?offset=abc",
])
def test_invalid_pagination(client, query):
    response = client.get(
        f"/api/inventory/lifecycle{query}",
        headers=USER_A,
    )

    assert response.status_code == 400


def test_transaction_rolls_back_on_commit_failure(
    app, client, monkeypatch
):
    item = add_inventory(client)

    def fail_commit():
        raise SQLAlchemyError("Simulated transaction failure")

    with monkeypatch.context() as patch:
        patch.setattr(db.session, "commit", fail_commit)

        with app.app_context():
            from backend.services.food_lifecycle import (
                record_lifecycle_event,
            )

            owner = db.session.get(
                InventoryItem, item["item_id"]
            ).user_id

            with pytest.raises(SQLAlchemyError):
                record_lifecycle_event(
                    owner, item["item_id"], "consumed", 2
                )

    assert inventory(client)[0]["quantity"] == 6
    assert history(client)["events"] == []

    with app.app_context():
        assert db.session.query(FoodLifecycleEvent).count() == 0
