/** Convert an inventory item from the API into the shape the Pantry page uses. */
export function toPantryItem(item) {
  return {
    item_id: item.item_id,
    name: item.name,
    quantity: item.quantity,
    unit: item.unit,
    category: item.category,
    expires: item.expiration_date || "Not set",
    storage_location: item.storage_location,
    icon: "🛒",
  };
}

/** Starting values for the edit form. */
export function toEditDraft(item) {
  return {
    name: item.name,
    quantity: String(item.quantity),
    unit: item.unit,
    category: item.category,
    storage_location: item.storage_location,
    expiration_date: item.expires === "Not set" ? "" : item.expires,
  };
}

/**
 * Build a PATCH body holding only the fields the user changed, so that
 * untouched values are never overwritten.
 */
export function getItemChanges(item, draft) {
  const original = toEditDraft(item);
  const changes = {};

  for (const field of Object.keys(original)) {
    const value = draft[field].trim();

    if (value !== original[field]) changes[field] = value;
  }

  // The API expects null, not an empty string, to clear a date.
  if (changes.expiration_date === "") changes.expiration_date = null;

  return changes;
}