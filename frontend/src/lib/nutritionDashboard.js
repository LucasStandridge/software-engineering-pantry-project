/**
 * Helpers for the nutrition dashboard. All values are per 100g.
 */

export const NUTRIENTS = [
  { key: "calories", label: "Calories", unit: "kcal" },
  { key: "protein", label: "Protein", unit: "%", dailyValue: 50 },
  { key: "carbohydrates", label: "Carbs", unit: "%", dailyValue: 275 },
  { key: "total_sugars", label: "Sugars", unit: "g" },
  { key: "fat", label: "Fat", unit: "%", dailyValue: 78 },
];


/**
 * Read one nutrient from a pantry item. Returns null when the food was not
 * matched or USDA has no value for it (0 is a real value and is kept).
 */
export function getNutrient(item, key) {
  const value = item?.nutrition?.[key];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/**
 * Return a sorted copy of the items. Items without a value for the nutrient
 * always come last, whichever direction is used.
 */
export function sortItemsByNutrient(items, key, direction = "desc") {
  const sign = direction === "asc" ? 1 : -1;

  return [...items].sort((a, b) => {
    const left = getNutrient(a, key);
    const right = getNutrient(b, key);

    if (left === null && right === null) return 0;
    if (left === null) return 1;
    if (right === null) return -1;

    return (left - right) * sign;
  });
}

/**
 * Return the item with the highest ("desc") or lowest ("asc") value for the
 * nutrient, or null if no item has a value.
 */
export function pickExtreme(items, key, direction = "desc") {
  const [first] = sortItemsByNutrient(items, key, direction);

  return first && getNutrient(first, key) !== null ? first : null;
}

/** Count items by lookup status. */
export function countStatuses(items) {
  const counts = { total: items.length, ok: 0, not_found: 0, unavailable: 0 };

  for (const item of items) {
    if (item.status in counts) counts[item.status] += 1;
  }

  return counts;
}

/** Width (0-100) of a bar for a value, relative to the largest value shown. */
export function barPercent(items, key, item) {
  const value = getNutrient(item, key);

  if (value === null) return 0;

  const largest = Math.max(
    0,
    ...items.map(entry => getNutrient(entry, key) ?? 0)
  );

  return largest === 0 ? 0 : Math.round((value / largest) * 100);
}

/** Format a nutrient value for display. */
export function formatNutrient(value, nutrient) {
  if (value === null || value === undefined) return "—";

  if (nutrient.dailyValue) {
    return `${Math.round((value / nutrient.dailyValue) * 100)}%`;
  }

  const rounded = Math.round(value * 10) / 10;

  return `${rounded} ${nutrient.unit}`;
}