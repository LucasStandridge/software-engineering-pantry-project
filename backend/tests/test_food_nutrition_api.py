"""Tests for GET /api/foods/nutrition."""

from unittest.mock import patch

import pytest

from backend.app import create_app
from backend.services import nutrition
from backend.services.nutrition import NutritionNotFound, NutritionUnavailable

SUMMARY = {
    "canonical_name": "AMERICAN CHEESE",
    "nutrition": {
        "calories": 368.0,
        "protein": 21.05,
        "total_sugars": 0.0,
        "carbohydrates": 5.26,
        "fat": 31.58,
    },
}

LOOKUP = "backend.routes.food_search.lookup_nutrition"


@pytest.fixture
def client():
    return create_app({"TESTING": True}).test_client()


@pytest.fixture(autouse=True)
def fresh_cache():
    nutrition.clear_cache()
    yield
    nutrition.clear_cache()


@patch(LOOKUP)
def test_returns_nutrition_for_name(mock_lookup, client):
    mock_lookup.return_value = SUMMARY

    response = client.get("/api/foods/nutrition?q=american%20cheese")

    assert response.status_code == 200
    assert response.get_json() == SUMMARY
    mock_lookup.assert_called_once_with("american cheese")


@patch(LOOKUP)
def test_not_found(mock_lookup, client):
    mock_lookup.side_effect = NutritionNotFound("No matching food found")

    response = client.get("/api/foods/nutrition?q=zzzz")

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"


@patch(LOOKUP)
def test_unavailable(mock_lookup, client):
    mock_lookup.side_effect = NutritionUnavailable("Food search is not configured")

    response = client.get("/api/foods/nutrition?q=milk")

    assert response.status_code == 503
    body = response.get_json()["error"]
    assert body["code"] == "service_unavailable"
    assert body["message"] == "Food search is not configured"


@pytest.mark.parametrize("url", [
    "/api/foods/nutrition",
    "/api/foods/nutrition?q=",
    "/api/foods/nutrition?q=%20%20",
])
@patch(LOOKUP)
def test_rejects_empty_query(mock_lookup, client, url):
    response = client.get(url)

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "bad_request"
    mock_lookup.assert_not_called()


@patch("backend.services.nutrition.foodData.summarize_food")
def test_end_to_end_through_service_with_search_shaped_data(mock_summarize, client):
    """The route, service and parser work together on a /foods/search item."""
    from backend.foodData import parse_food_data

    mock_summarize.side_effect = lambda query: parse_food_data({
        "description": "POTATO CHIPS",
        "foodCategory": "Chips, Pretzels & Snacks",
        "foodNutrients": [
            {"nutrientNumber": "203", "value": 3.53},
            {"nutrientNumber": "204", "value": 35.3},
            {"nutrientNumber": "205", "value": 45.9},
            {"nutrientNumber": "208", "value": 530},
            {"nutrientNumber": "269", "value": 3.53},
        ],
    })

    with patch("backend.foodData.API_KEY", "test-key"):
        response = client.get("/api/foods/nutrition?q=potato%20chips")

    assert response.status_code == 200
    assert response.get_json() == {
        "canonical_name": "POTATO CHIPS",
        "nutrition": {
            "calories": 530,
            "protein": 3.53,
            "total_sugars": 3.53,
            "carbohydrates": 45.9,
            "fat": 35.3,
        },
    }