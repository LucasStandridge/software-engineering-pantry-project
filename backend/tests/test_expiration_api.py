"""Tests for the inventory expiration summary API."""

import pytest
from uuid import UUID
from backend.app import create_app
from backend.extensions import db
from datetime import date, timedelta
from backend.models import InventoryItem

TEST_USER_ID = UUID("00000000-0000-0000-0000-000000000001")
TEST_CATEGORY = "Other"

@pytest.fixture
def client():
    """Create an isolated application with an empty inventory database."""
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "SUPABASE_URL": "http://supabase.test",
        "SUPABASE_PUBLISHABLE_KEY": "test-key",
    })

    with app.app_context():
        db.create_all()

        test_client = app.test_client()
        test_client.environ_base["HTTP_AUTHORIZATION"] = "Bearer token-a"
        yield test_client

        db.session.remove()
        db.drop_all()


def test_expiration_summary_empty_inventory(client):
    """An empty inventory should return zero counts."""
    response = client.get("/api/inventory/expiration-summary")

    assert response.status_code == 200
    assert response.get_json() == {
        "total": 0,
        "counts": {
            "expired": 0,
            "expiring_soon": 0,
            "fresh": 0,
            "unknown": 0,
        },
        "items": [],
    }

def test_expiration_summary_classifies_stored_items(client):
    """Verify the endpoint summarizes actual database records."""
    today = date.today()

    records = [
        ("Expired Milk", today - timedelta(days=1)),
        ("Expiring Eggs", today + timedelta(days=2)),
        ("Fresh Bread", today + timedelta(days=10)),
        ("Unknown Rice", None),
    ]

    for name, expiration_date in records:
        item = InventoryItem(
            name=name,
            quantity=1,
            unit="item",
            storage_location="Pantry",
            expiration_date=expiration_date,
            category=TEST_CATEGORY,
            user_id=TEST_USER_ID,
        )

        with client.application.app_context():
            db.session.add(item)
            db.session.commit()

    response = client.get("/api/inventory/expiration-summary")

    assert response.status_code == 200

    result = response.get_json()

    assert result["total"] == 4
    assert result["counts"] == {
        "expired": 1,
        "expiring_soon": 1,
        "fresh": 1,
        "unknown": 1,
    }

    statuses = {
        item["name"]: item["expiration_status"]
        for item in result["items"]
    }

    assert statuses == {
        "Expired Milk": "expired",
        "Expiring Eggs": "expiring_soon",
        "Fresh Bread": "fresh",
        "Unknown Rice": "unknown",
    }

def test_expiration_summary_warning_boundary(client):
    """Items expiring in 3 days are warnings; 4 days are fresh."""
    today = date.today()

    with client.application.app_context():
        db.session.add_all([
            InventoryItem(
                name="Three Day Item",
                quantity=1,
                unit="item",
                storage_location="Pantry",
                expiration_date=today + timedelta(days=3),
                category=TEST_CATEGORY,
                user_id=TEST_USER_ID,
            ),
            InventoryItem(
                name="Four Day Item",
                quantity=1,
                unit="item",
                storage_location="Pantry",
                expiration_date=today + timedelta(days=4),
                category=TEST_CATEGORY,
                user_id=TEST_USER_ID,
            ),
        ])
        db.session.commit()

    response = client.get("/api/inventory/expiration-summary")

    assert response.status_code == 200

    result = response.get_json()

    assert result["counts"]["expiring_soon"] == 1
    assert result["counts"]["fresh"] == 1


@pytest.mark.parametrize("authorization", [
    "",
    "Bearer ",
    "Bearer invalid-token",
])
def test_expiration_summary_requires_authentication(client, authorization):
    """Missing or invalid credentials cannot access inventory summaries."""
    response = client.get(
        "/api/inventory/expiration-summary",
        headers={"Authorization": authorization},
    )

    assert response.status_code == 401


def test_expiration_summary_isolates_users(client):
    """Counts and inventory records must belong only to the requesting user."""
    today = date.today()
    user_b = UUID("00000000-0000-0000-0000-000000000002")

    with client.application.app_context():
        db.session.add_all([
            InventoryItem(
                name="User A Milk",
                quantity=1,
                unit="item",
                storage_location="Fridge",
                expiration_date=today - timedelta(days=1),
                category="Other",
                user_id=TEST_USER_ID,
            ),
            InventoryItem(
                name="User A Eggs",
                quantity=1,
                unit="item",
                storage_location="Fridge",
                expiration_date=today + timedelta(days=2),
                category="Other",
                user_id=TEST_USER_ID,
            ),
            InventoryItem(
                name="User B Bread",
                quantity=1,
                unit="item",
                storage_location="Pantry",
                expiration_date=today + timedelta(days=10),
                category="Other",
                user_id=user_b,
            ),
        ])
        db.session.commit()

    response_a = client.get(
        "/api/inventory/expiration-summary",
        headers={"Authorization": "Bearer token-a"},
    )

    response_b = client.get(
        "/api/inventory/expiration-summary",
        headers={"Authorization": "Bearer token-b"},
    )

    assert response_a.status_code == 200
    assert response_b.status_code == 200

    result_a = response_a.get_json()
    result_b = response_b.get_json()

    assert result_a["total"] == 2
    assert result_a["counts"] == {
        "expired": 1,
        "expiring_soon": 1,
        "fresh": 0,
        "unknown": 0,
    }

    assert {item["name"] for item in result_a["items"]} == {
        "User A Milk",
        "User A Eggs",
    }

    assert result_b["total"] == 1
    assert result_b["counts"] == {
        "expired": 0,
        "expiring_soon": 0,
        "fresh": 1,
        "unknown": 0,
    }

    assert {item["name"] for item in result_b["items"]} == {
        "User B Bread",
    }
