"""Regression tests for personalized sustainability analytics."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

import pytest

from backend.app import create_app
from backend.extensions import db
from backend.models import FoodLifecycleEvent, InventoryItem
from backend.services.sustainability import (
    get_sustainability_summary,
    percentage_change,
    longest_consecutive_streak,
)


OWNER_A = UUID("00000000-0000-0000-0000-000000000001")
OWNER_B = UUID("00000000-0000-0000-0000-000000000002")

USER_A = {"Authorization": "Bearer token-a"}
USER_B = {"Authorization": "Bearer token-b"}

TODAY = date(2026, 12, 9)


@pytest.fixture
def app():
    application = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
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


def add_event(
    app,
    event_type="consumed",
    day=TODAY,
    quantity=1,
    unit="each",
    owner=OWNER_A,
    expiration=None,
):
    with app.app_context():
        db.session.add(FoodLifecycleEvent(
            user_id=owner,
            inventory_item_id=1,
            name="Apples",
            event_type=event_type,
            quantity=Decimal(str(quantity)),
            unit=unit,
            category="Produce",
            storage_location="Dry Pantry",
            expiration_date=expiration,
            occurred_at=datetime(
                day.year, day.month, day.day,
                12, tzinfo=timezone.utc,
            ),
        ))
        db.session.commit()


def summary(app, owner=OWNER_A):
    with app.app_context():
        return get_sustainability_summary(owner, TODAY)


def achievements(app):
    return {
        item["id"]: item
        for item in summary(app)["achievements"]
    }


def test_empty_history(app):
    result = summary(app)

    assert result["has_history"] is False
    assert result["current_week"]["consumed_events"] == 0
    assert result["current_week"]["wasted_events"] == 0
    assert result["current_week"]["consumption_share"] is None
    assert result["earned_achievement_count"] == 0
    assert len(result["achievements"]) == 6
    assert len(result["trends"]) == 8


def test_weekly_consumption_and_waste(app):
    add_event(app, "consumed")
    add_event(app, "consumed")
    add_event(app, "wasted")

    result = summary(app)["current_week"]

    assert result["consumed_events"] == 2
    assert result["wasted_events"] == 1
    assert result["total_events"] == 3
    assert result["consumption_share"] == 66.67


def test_corrections_excluded(app):
    add_event(app, "correction", quantity=20)

    result = summary(app)

    assert result["has_history"] is False
    assert result["lifetime"]["total_events"] == 0
    assert result["earned_achievement_count"] == 0


def test_quantities_grouped_by_unit(app):
    add_event(app, quantity=2, unit="each")
    add_event(app, quantity=1.5, unit="lbs")
    add_event(app, "wasted", quantity=0.5, unit="lbs")

    rows = {
        item["unit"]: item
        for item in summary(app)["current_week"]["quantities_by_unit"]
    }

    assert rows["each"]["consumed"] == 2
    assert rows["lbs"]["consumed"] == 1.5
    assert rows["lbs"]["wasted"] == 0.5


def test_units_normalized(app):
    add_event(app, quantity=2, unit="LBS")
    add_event(app, quantity=3, unit=" lbs ")

    rows = summary(app)["current_week"]["quantities_by_unit"]

    assert len(rows) == 1
    assert rows[0]["unit"] == "lbs"
    assert rows[0]["consumed"] == 5


def test_week_boundaries(app):
    add_event(app, day=date(2026, 12, 6))
    add_event(app, day=date(2026, 12, 7))
    add_event(app, day=date(2026, 12, 9))

    result = summary(app)

    assert result["current_week"]["start"] == "2026-12-07"
    assert result["current_week"]["consumed_events"] == 2
    assert result["previous_week"]["consumed_events"] == 1


def test_comparison_uses_matching_weekdays(app):
    add_event(app, day=date(2026, 11, 30))
    add_event(app, day=date(2026, 12, 2))
    add_event(app, day=date(2026, 12, 6))

    for _ in range(4):
        add_event(app, day=TODAY)

    result = summary(app)

    assert result["previous_week"]["consumed_events"] == 3
    assert result["comparison"]["previous_comparable"][
        "consumed_events"
    ] == 2
    assert result["comparison"]["consumed_change_percent"] == 100


def test_waste_comparison(app):
    for _ in range(4):
        add_event(app, "wasted", day=date(2026, 12, 1))

    add_event(app, "wasted")

    result = summary(app)

    assert result["comparison"]["wasted_change_percent"] == -75


@pytest.mark.parametrize("current,previous,expected", [
    (0, 0, None),
    (5, 0, None),
    (0, 5, -100),
    (5, 5, 0),
    (10, 5, 100),
])
def test_percentage_change(current, previous, expected):
    assert percentage_change(current, previous) == expected


def test_eight_week_trends(app):
    add_event(app, day=TODAY - timedelta(weeks=7))
    add_event(app, day=TODAY)

    trends = summary(app)["trends"]

    assert len(trends) == 8
    assert trends[0]["consumed_events"] == 1
    assert trends[-1]["consumed_events"] == 1
    assert trends[-1]["partial_week"] is True
    assert sum(row["consumed_events"] for row in trends) == 2


def test_older_history_preserved_in_lifetime(app):
    add_event(app, day=TODAY - timedelta(weeks=10))

    result = summary(app)

    assert result["lifetime"]["consumed_events"] == 1
    assert sum(
        row["consumed_events"] for row in result["trends"]
    ) == 0


def test_future_events_excluded(app):
    add_event(app, day=TODAY + timedelta(days=1))

    assert summary(app)["lifetime"]["total_events"] == 0


def test_first_steps_achievement(app):
    add_event(app)

    result = achievements(app)

    assert result["first_steps"]["earned"] is True
    assert result["food_saver"]["earned"] is False


def test_food_saver_achievement(app):
    for _ in range(10):
        add_event(app)

    assert achievements(app)["food_saver"]["earned"] is True


def test_distinct_consumption_days(app):
    for i in range(7):
        add_event(app, day=TODAY - timedelta(days=i))

    assert achievements(app)["consistent_cook"]["earned"] is True


def test_repeated_same_day_does_not_count_as_distinct(app):
    for _ in range(10):
        add_event(app)

    result = achievements(app)["consistent_cook"]

    assert result["earned"] is False
    assert result["progress"] == 1


def test_before_expiration_achievement(app):
    for _ in range(5):
        add_event(
            app,
            expiration=TODAY + timedelta(days=1),
        )

    assert achievements(app)["beat_the_clock"]["earned"] is True


def test_expired_or_unknown_expiration_not_rewarded(app):
    add_event(app, expiration=TODAY - timedelta(days=1))
    add_event(app, expiration=TODAY)
    add_event(app, expiration=None)

    assert achievements(app)["beat_the_clock"]["progress"] == 0


def test_mindful_pantry_achievement(app):
    for i in range(7):
        add_event(app, day=TODAY - timedelta(days=i))

    assert achievements(app)["mindful_pantry"]["earned"] is True


def test_recorded_waste_interrupts_streak(app):
    for i in range(7):
        add_event(app, day=TODAY - timedelta(days=i))

    add_event(
        app,
        "wasted",
        day=TODAY - timedelta(days=3),
    )

    result = achievements(app)["mindful_pantry"]

    assert result["earned"] is False
    assert result["progress"] == 3


def test_missing_days_interrupt_streak():
    days = {
        TODAY,
        TODAY - timedelta(days=1),
        TODAY - timedelta(days=3),
    }

    assert longest_consecutive_streak(days) == 2


def test_champion_achievement(app):
    for _ in range(50):
        add_event(app)

    assert achievements(app)[
        "sustainability_champion"
    ]["earned"] is True


def test_expired_inventory_is_not_recorded_waste(app):
    with app.app_context():
        for owner, expiration in [
            (OWNER_A, TODAY - timedelta(days=1)),
            (OWNER_A, TODAY),
            (OWNER_A, None),
            (OWNER_B, TODAY - timedelta(days=1)),
        ]:
            db.session.add(InventoryItem(
                user_id=owner,
                name="Milk",
                quantity=1,
                unit="each",
                storage_location="Fridge",
                category="Dairy",
                expiration_date=expiration,
            ))

        db.session.commit()

    result = summary(app)

    assert result["expired_inventory_count"] == 1
    assert result["current_week"]["wasted_events"] == 0


def test_service_isolates_users(app):
    add_event(app, owner=OWNER_A)
    add_event(app, "wasted", owner=OWNER_B)

    assert summary(app, OWNER_A)["lifetime"]["wasted_events"] == 0
    assert summary(app, OWNER_B)["lifetime"]["consumed_events"] == 0


@pytest.mark.parametrize("headers", [
    {},
    {"Authorization": "Bearer invalid-token"},
])
def test_api_requires_authentication(client, headers):
    response = client.get(
        "/api/sustainability/summary",
        headers=headers,
    )

    assert response.status_code == 401


def test_api_returns_private_summary(app, client):
    add_event(app, owner=OWNER_A)
    add_event(app, "wasted", owner=OWNER_B)

    first = client.get(
        "/api/sustainability/summary",
        headers=USER_A,
    )

    second = client.get(
        "/api/sustainability/summary",
        headers=USER_B,
    )

    assert first.status_code == 200
    assert second.status_code == 200

    assert first.get_json()["lifetime"]["consumed_events"] == 1
    assert first.get_json()["lifetime"]["wasted_events"] == 0

    assert second.get_json()["lifetime"]["consumed_events"] == 0
    assert second.get_json()["lifetime"]["wasted_events"] == 1

    assert "no-store" in first.headers["Cache-Control"]
    assert "private" in first.headers["Cache-Control"]
