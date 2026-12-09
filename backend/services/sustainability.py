"""Personalized food sustainability analytics."""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from backend.extensions import db
from backend.models import FoodLifecycleEvent, InventoryItem


def event_date(event):
    """Normalize event timestamps to UTC calendar dates."""
    timestamp = event.occurred_at

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    return timestamp.astimezone(timezone.utc).date()


def summarize_events(events):
    """Summarize recorded outcomes without mixing measurement units."""
    consumed = 0
    wasted = 0
    quantities = defaultdict(
        lambda: {
            "consumed": Decimal("0"),
            "wasted": Decimal("0"),
        }
    )

    for event in events:
        if event.event_type == "consumed":
            consumed += 1
        elif event.event_type == "wasted":
            wasted += 1
        else:
            continue

        unit = event.unit.strip().casefold()
        quantities[unit][event.event_type] += event.quantity

    total = consumed + wasted

    return {
        "consumed_events": consumed,
        "wasted_events": wasted,
        "total_events": total,
        "consumption_share": (
            round(consumed / total * 100, 2)
            if total else None
        ),
        "quantities_by_unit": [
            {
                "unit": unit,
                "consumed": float(values["consumed"]),
                "wasted": float(values["wasted"]),
            }
            for unit, values in sorted(quantities.items())
        ],
    }


def percentage_change(current, previous):
    """Do not calculate relative changes against a zero baseline."""
    if previous == 0:
        return None

    return round((current - previous) / previous * 100, 2)


def longest_consecutive_streak(days):
    """Calculate the longest consecutive sequence of qualifying dates."""
    longest = 0
    current = 0
    previous = None

    for day in sorted(days):
        if previous and day == previous + timedelta(days=1):
            current += 1
        else:
            current = 1

        longest = max(longest, current)
        previous = day

    return longest


def calculate_achievements(events):
    consumed = [
        event for event in events
        if event.event_type == "consumed"
    ]

    consumption_days = {
        event_date(event) for event in consumed
    }

    waste_days = {
        event_date(event)
        for event in events
        if event.event_type == "wasted"
    }

    before_expiration = sum(
        1 for event in consumed
        if event.expiration_date is not None
        and event_date(event) < event.expiration_date
    )

    waste_free_streak = longest_consecutive_streak(
        consumption_days - waste_days
    )

    definitions = [
        (
            "first_steps",
            "First Steps",
            "Record your first consumption event.",
            len(consumed), 1,
        ),
        (
            "food_saver",
            "Food Saver",
            "Record 10 consumption events.",
            len(consumed), 10,
        ),
        (
            "consistent_cook",
            "Consistent Cook",
            "Record consumption on 7 distinct days.",
            len(consumption_days), 7,
        ),
        (
            "beat_the_clock",
            "Beat the Clock",
            "Record 5 consumption events before expiration.",
            before_expiration, 5,
        ),
        (
            "mindful_pantry",
            "Mindful Pantry",
            "Record consumption for 7 consecutive days without recorded waste.",
            waste_free_streak, 7,
        ),
        (
            "sustainability_champion",
            "Sustainability Champion",
            "Record 50 consumption events.",
            len(consumed), 50,
        ),
    ]

    return [
        {
            "id": identifier,
            "name": name,
            "description": description,
            "progress": min(progress, target),
            "target": target,
            "earned": progress >= target,
        }
        for identifier, name, description, progress, target
        in definitions
    ]


def get_sustainability_summary(user_id, today=None):
    """Calculate private weekly and historical sustainability statistics."""
    if user_id is None:
        raise ValueError("An authenticated user is required")

    if today is None:
        today = datetime.now(timezone.utc).date()

    events = db.session.execute(
        db.select(FoodLifecycleEvent)
        .where(
            FoodLifecycleEvent.user_id == user_id,
            FoodLifecycleEvent.event_type.in_(
                ["consumed", "wasted"]
            ),
        )
        .order_by(FoodLifecycleEvent.occurred_at)
    ).scalars().all()

    events = [
        event for event in events
        if event_date(event) <= today
    ]

    # Calendar weeks start on Monday.
    current_start = today - timedelta(days=today.weekday())
    previous_start = current_start - timedelta(days=7)

    current = summarize_events([
        event for event in events
        if current_start <= event_date(event) <= today
    ])

    previous = summarize_events([
        event for event in events
        if previous_start <= event_date(event) < current_start
    ])

    # Compare matching weekdays rather than comparing a partial
    # current week with an entire previous week.
    previous_comparable = summarize_events([
        event for event in events
        if previous_start <= event_date(event)
        <= previous_start + timedelta(days=today.weekday())
    ])

    comparison = {
        "consumed_change_percent": percentage_change(
            current["consumed_events"],
            previous_comparable["consumed_events"],
        ),
        "wasted_change_percent": percentage_change(
            current["wasted_events"],
            previous_comparable["wasted_events"],
        ),
        "previous_comparable": previous_comparable,
    }

    trends = []

    for weeks_ago in reversed(range(8)):
        start = current_start - timedelta(weeks=weeks_ago)
        end = start + timedelta(days=6)

        metrics = summarize_events([
            event for event in events
            if start <= event_date(event) <= min(end, today)
        ])

        trends.append({
            "week_start": start.isoformat(),
            "week_end": min(end, today).isoformat(),
            "partial_week": end > today,
            **metrics,
        })

    expired_count = db.session.scalar(
        db.select(db.func.count(InventoryItem.item_id))
        .where(
            InventoryItem.user_id == user_id,
            InventoryItem.expiration_date < today,
        )
    )

    achievements = calculate_achievements(events)

    return {
        "as_of": today.isoformat(),
        "timezone": "UTC",
        "current_week": {
            "start": current_start.isoformat(),
            "end": today.isoformat(),
            **current,
        },
        "previous_week": {
            "start": previous_start.isoformat(),
            "end": (
                current_start - timedelta(days=1)
            ).isoformat(),
            **previous,
        },
        "comparison": comparison,
        "trends": trends,
        "lifetime": summarize_events(events),
        "expired_inventory_count": expired_count or 0,
        "achievements": achievements,
        "earned_achievement_count": sum(
            1 for achievement in achievements
            if achievement["earned"]
        ),
        "has_history": bool(events),
    }
