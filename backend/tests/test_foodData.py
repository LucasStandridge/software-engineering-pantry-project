import unittest
from copy import deepcopy
from unittest.mock import patch, call

import requests

from backend.foodData import parse_food_data, summarize_food, search_nutrition, API_KEY, BASE


# ---------------------------------------------------------------------------
# Shared sample data
# Tests should never modify these directly. Use deepcopy() and change the copy.
# ---------------------------------------------------------------------------

SAMPLE_FDC_ID = 2054688

def make_nutrient(nutrient_id, number, name, unit, amount):
    """Build one entry of 'foodNutrients' in the same shape the FDC API returns."""
    return {
        "type": "FoodNutrient",
        "nutrient": {
            "id": nutrient_id,
            "number": number,
            "name": name,
            "unitName": unit,
        },
        "amount": amount,
    }


# Sample response from GET /food/{fdcId} for a branded food (American cheese)
SAMPLE_FOOD = {
    "fdcId": SAMPLE_FDC_ID,
    "dataType": "Branded",
    "description": "AMERICAN CHEESE",
    "brandOwner": "World Cheese Co. Inc.",
    "brandedFoodCategory": "Cheese",
    "servingSize": 28.0,
    "servingSizeUnit": "g",
    "foodNutrients": [
        make_nutrient(1003, "203", "Protein", "g", 21.05),
        make_nutrient(1004, "204", "Total lipid (fat)", "g", 31.58),
        make_nutrient(2000, "269", "Sugars, Total", "g", 0.0),
        make_nutrient(1005, "205", "Carbohydrate, by difference", "g", 5.26),
        make_nutrient(1008, "208", "Energy", "kcal", 368.0),
        # Nutrients that exist in the response but that parse_food_data doesn't track
        make_nutrient(1093, "307", "Sodium, Na", "mg", 1250.0),
        make_nutrient(1079, "291", "Fiber, total dietary", "g", 0.0),
    ],
}

# What parse_food_data should return for SAMPLE_FOOD (name and nutrition only)
EXPECTED_SUMMARY = {
    "canonical_name": "AMERICAN CHEESE",
    "nutrition": {
        "calories": 368.0,
        "protein": 21.05,
        "total_sugars": 0.0,
        "carbohydrates": 5.26,
        "fat": 31.58,
    },
}

def make_search_nutrient(number, name, unit, value):
    """Build one entry of 'foodNutrients' as /foods/search returns it (flat)."""
    return {
        "nutrientName": name,
        "nutrientNumber": number,
        "unitName": unit,
        "value": value,
    }


# One item from GET /foods/search. Unlike GET /food/{id}, nutrients are flat
# ({"nutrientNumber", "value"}) and 'foodCategory' is a plain string.
SAMPLE_SEARCH_FOOD = {
    "fdcId": SAMPLE_FDC_ID,
    "dataType": "Branded",
    "description": "AMERICAN CHEESE",
    "brandOwner": "World Cheese Co. Inc.",
    "foodCategory": "Cheese",
    "foodNutrients": [
        make_search_nutrient("203", "Protein", "G", 21.05),
        make_search_nutrient("204", "Total lipid (fat)", "G", 31.58),
        make_search_nutrient("269", "Total Sugars", "G", 0.0),
        make_search_nutrient("205", "Carbohydrate, by difference", "G", 5.26),
        make_search_nutrient("208", "Energy", "KCAL", 368.0),
        make_search_nutrient("307", "Sodium, Na", "MG", 1250.0),
    ],
}

# Sample response from GET /foods/search. Only the first result should be used
SAMPLE_SEARCH_RESPONSE = {
    "totalHits": 2,
    "currentPage": 1,
    "totalPages": 1,
    "foods": [
        deepcopy(SAMPLE_SEARCH_FOOD),
        {**deepcopy(SAMPLE_SEARCH_FOOD), "fdcId": 1538991, "brandOwner": "Another Cheese Co."},
    ],
}


def no_results_response():
    response = deepcopy(SAMPLE_SEARCH_RESPONSE)
    response["totalHits"] = 0
    response["foods"] = []
    return response


class TestParseFoodData(unittest.TestCase):

    # Shape returned by GET /food/{id}
    def test_parse_food_data_correct_summary_for_detail_shape(self):
        self.assertEqual(parse_food_data(deepcopy(SAMPLE_FOOD)), EXPECTED_SUMMARY)

    # Shape returned by GET /foods/search (flat nutrients, string foodCategory)
    def test_parse_food_data_correct_summary_for_search_shape(self):
        self.assertEqual(parse_food_data(deepcopy(SAMPLE_SEARCH_FOOD)), EXPECTED_SUMMARY)

    # A real search result: foodCategory is a string and there is no brandedFoodCategory
    def test_parse_food_data_accepts_string_food_category(self):
        food_item = deepcopy(SAMPLE_SEARCH_FOOD)
        food_item["foodCategory"] = "Chips, Pretzels & Snacks"

        self.assertEqual(parse_food_data(food_item), EXPECTED_SUMMARY)

    # Only the name and nutrition are returned
    def test_parse_food_data_returns_only_name_and_nutrition(self):
        self.assertEqual(
            set(parse_food_data(deepcopy(SAMPLE_FOOD))), {"canonical_name", "nutrition"}
        )

    # Test that it correctly parses nutrients, leaving as None if it isn't in the dict
    def test_parse_food_data_handles_missing_nutrients(self):
        # Keep only protein, remove every other nutrient
        food_item = deepcopy(SAMPLE_FOOD)
        food_item["foodNutrients"] = [
            n for n in food_item["foodNutrients"] if n["nutrient"]["number"] == "203"
        ]

        expected_summary = deepcopy(EXPECTED_SUMMARY)
        for key in expected_summary["nutrition"]:
            if key != "protein":
                expected_summary["nutrition"][key] = None

        self.assertEqual(parse_food_data(food_item), expected_summary)

    # Test that an empty nutrient list leaves every nutrition value as None
    def test_parse_food_data_handles_empty_nutrient_list(self):
        food_item = deepcopy(SAMPLE_FOOD)
        food_item["foodNutrients"] = []

        expected_summary = deepcopy(EXPECTED_SUMMARY)
        for key in expected_summary["nutrition"]:
            expected_summary["nutrition"][key] = None

        self.assertEqual(parse_food_data(food_item), expected_summary)

    # Test that nutrient numbers we don't track (ex. 307 = sodium) don't affect the summary
    def test_parse_food_data_ignores_unrecognized_nutrients(self):
        # SAMPLE_FOOD already contains sodium (307) and fiber (291)
        result = parse_food_data(deepcopy(SAMPLE_FOOD))

        self.assertEqual(result, EXPECTED_SUMMARY)
        self.assertEqual(
            set(result["nutrition"].keys()),
            {"calories", "protein", "total_sugars", "carbohydrates", "fat"}
        )
        self.assertNotIn(1250.0, result["nutrition"].values())  # Sodium amount

    # Test that a nutrient with an amount of 0.0 is kept as 0.0 rather than treated as missing
    def test_parse_food_data_keeps_zero_amounts(self):
        # Total sugars is 0.0 in both samples
        for sample in (SAMPLE_FOOD, SAMPLE_SEARCH_FOOD):
            result = parse_food_data(deepcopy(sample))

            self.assertEqual(result["nutrition"]["total_sugars"], 0.0)
            self.assertIsNotNone(result["nutrition"]["total_sugars"])

    # Fallback codes are used when the first-choice nutrient code is missing
    def test_parse_food_data_uses_fallback_nutrient_codes(self):
        food_item = deepcopy(SAMPLE_SEARCH_FOOD)
        food_item["foodNutrients"] = [make_search_nutrient("957", "Energy (Atwater General)", "KCAL", 120.0)]

        self.assertEqual(parse_food_data(food_item)["nutrition"]["calories"], 120.0)

    # Without a description there is nothing to name the food, so it raises
    def test_parse_food_data_raises_when_description_missing(self):
        food_item = deepcopy(SAMPLE_FOOD)
        del food_item["description"]

        with self.assertRaises(KeyError):
            parse_food_data(food_item)


class TestSearchNutrition(unittest.TestCase):

    # Make sure it returns the first food item it finds
    @patch("backend.foodData.requests.get")
    def test_search_nutrition_returns_first_result(self, mock_get):
        mock_get.return_value.json.return_value = deepcopy(SAMPLE_SEARCH_RESPONSE)

        result = search_nutrition("american cheese")

        self.assertEqual(result["fdcId"], SAMPLE_FDC_ID)
        self.assertEqual(result["description"], "AMERICAN CHEESE")

    # Make sure api is called correctly
    @patch("backend.foodData.requests.get")
    def test_search_nutrition_calls_api_with_correct_url_and_params(self, mock_get):
        mock_get.return_value.json.return_value = deepcopy(SAMPLE_SEARCH_RESPONSE)

        search_nutrition("american cheese")

        mock_get.assert_called_once_with(
            f"{BASE}/foods/search",
            params={"api_key": API_KEY, "query": "american cheese", "pageSize": 1}
        )

    # No results: the search response has an empty list, so indexing it raises
    @patch("backend.foodData.requests.get")
    def test_search_nutrition_raises_index_error_when_no_results(self, mock_get):
        mock_get.return_value.json.return_value = no_results_response()

        with self.assertRaises(IndexError):
            search_nutrition("not a real food")

    # Network errors are not swallowed
    @patch("backend.foodData.requests.get")
    def test_search_nutrition_raises_on_network_error(self, mock_get):
        mock_get.side_effect = requests.Timeout("Request timed out")

        with self.assertRaises(requests.Timeout):
            search_nutrition("american cheese")

    # An error body (bad key, rate limit) has no 'foods' key
    @patch("backend.foodData.requests.get")
    def test_search_nutrition_raises_key_error_when_foods_missing(self, mock_get):
        mock_get.return_value.json.return_value = {"error": {"code": "API_KEY_INVALID"}}

        with self.assertRaises(KeyError):
            search_nutrition("american cheese")

    # Make sure a food is returned when including a brand with hits
    @patch("backend.foodData.requests.get")
    def test_search_nutrition_uses_brand_search_when_it_has_hits(self, mock_get):
        mock_get.return_value.json.return_value = deepcopy(SAMPLE_SEARCH_RESPONSE)

        result = search_nutrition("american cheese", "World Cheese Co. Inc.")

        self.assertEqual(result["fdcId"], SAMPLE_FDC_ID)
        mock_get.assert_called_once_with(
            f"{BASE}/foods/search",
            params={"api_key": API_KEY, "query": "american cheese",
                    "brandOwner": "World Cheese Co. Inc.", "pageSize": 1}
        )

    # Make sure the general search is used when the brand search finds nothing
    @patch("backend.foodData.requests.get")
    def test_search_nutrition_falls_back_to_general_search_when_brand_has_no_hits(self, mock_get):
        mock_get.return_value.json.side_effect = [
            no_results_response(),
            deepcopy(SAMPLE_SEARCH_RESPONSE),
        ]

        result = search_nutrition("american cheese", "Unknown Brand")

        self.assertEqual(result["fdcId"], SAMPLE_FDC_ID)
        self.assertEqual(mock_get.call_args_list, [
            call(f"{BASE}/foods/search",
                 params={"api_key": API_KEY, "query": "american cheese", "brandOwner": "Unknown Brand", "pageSize": 1}),
            call(f"{BASE}/foods/search",
                 params={"api_key": API_KEY, "query": "american cheese", "pageSize": 1}),
        ])


class TestSummarizeFood(unittest.TestCase):

    @patch("backend.foodData.requests.get")
    def test_summarize_food_outputs_correct_summary(self, mock_get):
        # Mock the API response so no real request is made
        mock_get.return_value.json.return_value = deepcopy(SAMPLE_SEARCH_RESPONSE)

        self.assertEqual(summarize_food("american cheese"), EXPECTED_SUMMARY)

    @patch("backend.foodData.requests.get")
    def test_summarize_food_makes_a_single_search_request(self, mock_get):
        mock_get.return_value.json.return_value = deepcopy(SAMPLE_SEARCH_RESPONSE)

        summarize_food("american cheese")

        mock_get.assert_called_once_with(
            f"{BASE}/foods/search",
            params={"api_key": API_KEY, "query": "american cheese", "pageSize": 1}
        )

    @patch("backend.foodData.requests.get")
    def test_summarize_food_raises_on_network_error(self, mock_get):
        mock_get.side_effect = requests.ConnectionError("Network down")

        with self.assertRaises(requests.ConnectionError):
            summarize_food("american cheese")

    @patch("backend.foodData.requests.get")
    def test_summarize_food_raises_when_no_results(self, mock_get):
        mock_get.return_value.json.return_value = no_results_response()

        with self.assertRaises(IndexError):
            summarize_food("not a real food")

    @patch("backend.foodData.requests.get")
    def test_summarize_food_raises_on_invalid_json(self, mock_get):
        mock_get.return_value.json.side_effect = ValueError("No JSON object could be decoded")

        with self.assertRaises(ValueError):
            summarize_food("american cheese")


if __name__ == "__main__":
    unittest.main()