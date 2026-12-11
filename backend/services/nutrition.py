"""Name-based nutrition lookups built on foodData.py.

foodData.summarize_food searches USDA FoodData Central by name and returns
{"canonical_name": ..., "nutrition": {...}} (per 100g). It raises on failure,
so this module turns those failures into two clear exceptions for the Flask
routes, and caches successful lookups so reopening the dashboard does not
repeat USDA requests.
"""

import time
from copy import deepcopy

import requests

from backend import foodData

CACHE_TTL_SECONDS = 24 * 60 * 60
MAX_CACHE_ENTRIES = 500

# normalized name -> (expires_at, summary). Lives in this process only, so it
# is emptied whenever the server restarts.
_cache = {}


class NutritionNotFound(Exception):
    """USDA returned no food for the name."""


class NutritionUnavailable(Exception):
    """The lookup could not be completed (not configured, network, bad reply)."""


def normalize_name(name):
    """Collapse whitespace and ignore case, so 'Milk ' and 'milk' match."""
    return " ".join(str(name).split()).casefold()


def clear_cache():
    _cache.clear()


def lookup_nutrition(name, *, use_network=True):
    """Return {"canonical_name": ..., "nutrition": {...}} for a food name.

    Raises NutritionNotFound if USDA has no match, or NutritionUnavailable if
    the lookup could not be completed. With use_network=False only the cache is
    used, so a cache miss raises NutritionUnavailable.
    """
    query = " ".join(str(name).split())
    key = query.casefold()

    if not key:
        raise NutritionNotFound("Food name is empty")

    now = time.monotonic()
    entry = _cache.get(key)

    if entry is not None and entry[0] > now:
        return deepcopy(entry[1])

    if not use_network:
        raise NutritionUnavailable("Nutrition lookup was skipped")

    if not foodData.API_KEY:
        raise NutritionUnavailable("Food search is not configured")

    try:
        summary = foodData.summarize_food(query)
    except IndexError as err:
        # USDA answered, but the search had no results.
        raise NutritionNotFound("No matching food found") from err
    except (
        requests.RequestException,  # network errors, timeouts
        ValueError,                 # reply was not JSON
        KeyError,                   # error reply, e.g. bad key or rate limit
        TypeError,
        AttributeError,
    ) as err:
        raise NutritionUnavailable(
            "USDA nutrition lookup is temporarily unavailable"
        ) from err

    if len(_cache) >= MAX_CACHE_ENTRIES:
        _cache.pop(next(iter(_cache)))  # drop the oldest entry

    _cache[key] = (now + CACHE_TTL_SECONDS, deepcopy(summary))

    return summary