import { useState } from "react";
import { getItemChanges, toEditDraft } from "./lib/pantryItem.js";

const units = ["each", "lbs", "oz", "g", "kg", "cups", "bottles", "cans"];
const locations = ["Fridge", "Freezer", "Dry Pantry"];
const categories = [
  "Other", "Produce", "Dairy", "Meat", "Grains",
  "Frozen", "Canned", "Beverages", "Snacks", "Condiments",
];

// Keep a saved value selectable even if it is not one of the standard options.
function withCurrent(options, current) {
  return options.includes(current) ? options : [current, ...options];
}

export default function EditItemForm({ item, busy, error, onSave, onCancel }) {
  const [draft, setDraft] = useState(() => toEditDraft(item));

  const bind = (field) => ({
    value: draft[field],
    disabled: busy,
    onChange: (e) => setDraft({ ...draft, [field]: e.target.value }),
  });

  const renderOptions = (options, current) =>
    withCurrent(options, current).map((option) => (
      <option key={option} value={option}>{option}</option>
    ));

  return (
    <form
      className="edit-item-form"
      aria-label={`Edit ${item.name}`}
      onSubmit={(e) => {
        e.preventDefault();
        onSave(getItemChanges(item, draft));
      }}
    >
      <label>
        Name
        <input type="text" maxLength={100} required autoFocus {...bind("name")} />
      </label>

      <label>
        Quantity
        <input type="number" min="0.01" step="0.01" required {...bind("quantity")} />
      </label>

      <label>
        Unit
        <select {...bind("unit")}>{renderOptions(units, item.unit)}</select>
      </label>

      <label>
        Category
        <select {...bind("category")}>
          {renderOptions(categories, item.category)}
        </select>
      </label>

      <label>
        Storage Location
        <select {...bind("storage_location")}>
          {renderOptions(locations, item.storage_location)}
        </select>
      </label>

      <label>
        Expiration Date
        <input type="date" {...bind("expiration_date")} />
      </label>

      {error && (
        <p className="pantry-error" role="alert">{error}</p>
      )}

      <div className="edit-item-actions">
        <button type="submit" disabled={busy}>
          {busy ? "Saving..." : "Save Changes"}
        </button>
        <button type="button" disabled={busy} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}