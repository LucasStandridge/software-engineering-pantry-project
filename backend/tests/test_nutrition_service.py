"""Tests for the name-based nutrition lookup service."""

from unittest.mock import patch

import pytest
import requests

from backend.services import nutrition
from backend.services.nutrition import (
    NutritionNotFound,
    NutritionUnavailable,
    lookup_nutrition,
    normalize_name,
)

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

SUMMARIZE = "backend.services.nutrition.foodData.summarize_food"


@pytest.fixture(autouse=True)
def fresh_state():
    nutrition.clear_cache()
    with patch("backend.foodData.API_KEY", "test-key"):
        yield
    nutrition.clear_cache()


def test_normalize_name_collapses_whitespace_and_case():
    assert normalize_name("  Whole   MILK ") == "whole milk"


@patch(SUMMARIZE)
def test_returns_summary(mock_summarize):
    mock_summarize.return_value = SUMMARY

    assert lookup_nutrition("american cheese") == SUMMARY


@patch(SUMMARIZE)
def test_query_has_whitespace_collapsed(mock_summarize):
    mock_summarize.return_value = SUMMARY

    lookup_nutrition("  american   cheese ")

    mock_summarize.assert_called_once_with("american cheese")


@patch(SUMMARIZE)
def test_second_lookup_uses_cache_regardless_of_case(mock_summarize):
    mock_summarize.return_value = SUMMARY

    lookup_nutrition("American Cheese")
    lookup_nutrition("american  cheese")

    assert mock_summarize.call_count == 1


@patch(SUMMARIZE)
def test_cached_result_cannot_be_changed_by_callers(mock_summarize):
    mock_summarize.return_value = SUMMARY

    first = lookup_nutrition("american cheese")
    first["nutrition"]["calories"] = 0

    assert lookup_nutrition("american cheese")["nutrition"]["calories"] == 368.0


@patch(SUMMARIZE)
def test_cache_entries_expire(mock_summarize):
    mock_summarize.return_value = SUMMARY

    with patch("backend.services.nutrition.time.monotonic", return_value=1000.0):
        lookup_nutrition("american cheese")

    after_expiry = 1000.0 + nutrition.CACHE_TTL_SECONDS + 1

    with patch("backend.services.nutrition.time.monotonic", return_value=after_expiry):
        lookup_nutrition("american cheese")

    assert mock_summarize.call_count == 2


@patch(SUMMARIZE)
def test_cache_drops_oldest_entry_when_full(mock_summarize):
    mock_summarize.return_value = SUMMARY

    with patch.object(nutrition, "MAX_CACHE_ENTRIES", 2):
        lookup_nutrition("one")
        lookup_nutrition("two")
        lookup_nutrition("three")

    assert set(nutrition._cache) == {"two", "three"}


@patch(SUMMARIZE)
def test_no_results_raises_not_found(mock_summarize):
    mock_summarize.side_effect = IndexError("list index out of range")

    with pytest.raises(NutritionNotFound):
        lookup_nutrition("zzzz")


@pytest.mark.parametrize("error", [
    requests.ConnectionError("down"),
    requests.Timeout("slow"),
    ValueError("not json"),
    KeyError("foods"),
    TypeError("bad shape"),
    AttributeError("bad shape"),
])
@patch(SUMMARIZE)
def test_failures_raise_unavailable(mock_summarize, error):
    mock_summarize.side_effect = error

    with pytest.raises(NutritionUnavailable):
        lookup_nutrition("american cheese")


@patch(SUMMARIZE)
def test_failures_are_not_cached(mock_summarize):
    mock_summarize.side_effect = [requests.Timeout("slow"), SUMMARY]

    with pytest.raises(NutritionUnavailable):
        lookup_nutrition("american cheese")

    assert lookup_nutrition("american cheese") == SUMMARY


@patch(SUMMARIZE)
def test_blank_name_is_not_found_without_calling_usda(mock_summarize):
    with pytest.raises(NutritionNotFound):
        lookup_nutrition("   ")

    mock_summarize.assert_not_called()


@patch(SUMMARIZE)
def test_missing_api_key_is_unavailable(mock_summarize):
    with patch("backend.foodData.API_KEY", None):
        with pytest.raises(NutritionUnavailable, match="not configured"):
            lookup_nutrition("american cheese")

    mock_summarize.assert_not_called()


@patch(SUMMARIZE)
def test_use_network_false_serves_cache_only(mock_summarize):
    mock_summarize.return_value = SUMMARY
    lookup_nutrition("american cheese")

    assert lookup_nutrition("american cheese", use_network=False) == SUMMARY

    with pytest.raises(NutritionUnavailable):
        lookup_nutrition("milk", use_network=False)

    assert mock_summarize.call_count == 1