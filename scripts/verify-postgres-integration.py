"""Verify application access to an isolated, secured PostgreSQL database."""

from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

from sqlalchemy import text

from backend.app import create_app
from backend.extensions import db


DATABASE_URL = (
    "postgresql+psycopg://"
    "pantry_test:local_test_only@127.0.0.1:55432/pantry_test"
)

OWNER_A = "00000000-0000-0000-0000-000000000001"
OWNER_B = "00000000-0000-0000-0000-000000000002"

USER_A = {"Authorization": "Bearer token-a"}
USER_B = {"Authorization": "Bearer token-b"}

TOKENS = {
    "token-a": OWNER_A,
    "token-b": OWNER_B,
}

NAME = f"Integration Test {uuid4().hex[:12]}"

app = create_app({
    "TESTING": True,
    "SQLALCHEMY_DATABASE_URI": DATABASE_URL,
    "SUPABASE_URL": "http://supabase.test",
    "SUPABASE_PUBLISHABLE_KEY": "test-key",
})


def fake_create_client(url, key):
    client = MagicMock()

    def get_user(token):
        if token not in TOKENS:
            raise ValueError("Invalid token")

        return SimpleNamespace(
            user=SimpleNamespace(id=TOKENS[token])
        )

    client.auth.get_user.side_effect = get_user

    return client


def check(response, expected):
    assert response.status_code == expected, (
        response.status_code,
        response.get_json(),
    )

    return response.get_json()


def snapshot():
    with db.engine.connect() as conn:
        return {
            table: conn.execute(
                text(f"SELECT count(*) FROM public.{table}")
            ).scalar_one()
            for table in (
                "inventory_items",
                "grocery_items",
                "food_lifecycle_events",
            )
        }


with app.app_context():
    url = db.engine.url

    assert url.host == "127.0.0.1"
    assert url.port == 55432
    assert url.database == "pantry_test"
    assert url.username == "pantry_test"

    with db.engine.connect() as conn:
        assert conn.execute(
            text("SELECT current_database()")
        ).scalar_one() == "pantry_test"

        assert conn.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one() == "71a1b2c3d4e5"

    before = snapshot()

    assert before == {
        "inventory_items": 2,
        "grocery_items": 0,
        "food_lifecycle_events": 0,
    }, before

    print("PASS: Isolated secured database confirmed")

try:
    with patch("backend.auth.create_client", fake_create_client):
        client = app.test_client()

        check(client.get("/api/items"), 401)
        check(client.get("/api/inventory"), 401)
        check(client.get("/api/inventory/lifecycle"), 401)
        check(client.get("/api/sustainability/summary"), 401)

        print("PASS: Unauthenticated requests rejected")

        item = check(
            client.post(
                "/api/items",
                json={"name": NAME},
                headers=USER_A,
            ),
            201,
        )["item"]

        item_id = item["id"]

        groceries_a = check(
            client.get("/api/items", headers=USER_A), 200
        )["items"]

        groceries_b = check(
            client.get("/api/items", headers=USER_B), 200
        )["items"]

        assert any(i["id"] == item_id for i in groceries_a)
        assert not any(i["id"] == item_id for i in groceries_b)

        print("PASS: Grocery persistence and ownership isolation")

        check(
            client.post(
                f"/api/items/{item_id}/increment",
                headers=USER_B,
            ),
            404,
        )

        print("PASS: Cross-user grocery modification rejected")

        check(
            client.patch(
                f"/api/items/{item_id}/storage-location",
                json={"location": "Dry Pantry"},
                headers=USER_A,
            ),
            200,
        )

        check(
            client.post(
                f"/api/items/{item_id}/toggle-checked",
                headers=USER_A,
            ),
            200,
        )

        check(
            client.post(
                "/api/items/complete",
                headers=USER_A,
            ),
            200,
        )

        inventory_a = check(
            client.get("/api/inventory", headers=USER_A),
            200,
        )["items"]

        assert any(
            i["name"].casefold() == NAME.casefold()
            for i in inventory_a
        )

        assert not any(
            i["id"] == item_id
            for i in check(
                client.get("/api/items", headers=USER_A),
                200,
            )["items"]
        )

        print("PASS: Transactional grocery-to-inventory transfer")

        lifecycle_item = check(
            client.post(
                "/api/inventory",
                json={
                    "name": NAME,
                    "quantity": 6,
                    "unit": "each",
                    "storage_location": "Dry Pantry",
                    "category": "Produce",
                    "expiration_date": (
                        date.today() + timedelta(days=7)
                    ).isoformat(),
                },
                headers=USER_A,
            ),
            201,
        )["item"]

        inventory_id = lifecycle_item["item_id"]

        check(
            client.get(
                f"/api/inventory/{inventory_id}",
                headers=USER_B,
            ),
            404,
        )

        check(
            client.post(
                f"/api/inventory/{inventory_id}/lifecycle",
                json={"event_type": "consumed", "quantity": 1},
                headers=USER_B,
            ),
            404,
        )

        print("PASS: Cross-user inventory access rejected")

        for event_type, quantity, remaining in (
            ("consumed", 2, 4),
            ("wasted", 1, 3),
        ):
            result = check(
                client.post(
                    f"/api/inventory/{inventory_id}/lifecycle",
                    json={
                        "event_type": event_type,
                        "quantity": quantity,
                    },
                    headers=USER_A,
                ),
                201,
            )

            assert result["remaining_quantity"] == remaining
            assert result["event"]["event_type"] == event_type

        print("PASS: Consumption and waste recorded")

        history_a = check(
            client.get(
                "/api/inventory/lifecycle",
                headers=USER_A,
            ),
            200,
        )["events"]

        history_b = check(
            client.get(
                "/api/inventory/lifecycle",
                headers=USER_B,
            ),
            200,
        )["events"]

        assert len(history_a) == 2
        assert history_b == []

        print("PASS: Lifecycle history isolation")

        summary_a = check(
            client.get(
                "/api/sustainability/summary",
                headers=USER_A,
            ),
            200,
        )

        summary_b = check(
            client.get(
                "/api/sustainability/summary",
                headers=USER_B,
            ),
            200,
        )

        assert summary_a["lifetime"]["total_events"] == 2
        assert summary_b["lifetime"]["total_events"] == 0

        print("PASS: Personalized sustainability analytics")

finally:
    with app.app_context():
        db.session.remove()

        with db.engine.begin() as conn:
            for table, column in (
                ("food_lifecycle_events", "name"),
                ("grocery_items", "name"),
                ("inventory_items", "item_name"),
            ):
                conn.execute(
                    text(
                        f"DELETE FROM public.{table} "
                        f"WHERE lower({column}) = lower(:name) "
                        "AND user_id = :owner"
                    ),
                    {"name": NAME, "owner": OWNER_A},
                )

        after = snapshot()

        assert before == after, (before, after)

        print("PASS: Original database record counts preserved")

print("PASS: PostgreSQL application integration verified")
