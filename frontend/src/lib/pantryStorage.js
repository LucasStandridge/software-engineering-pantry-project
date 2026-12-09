export function getStorageSection(location) {
  const value = String(location ?? "").trim().toLowerCase();

  switch (value) {
    case "fridge":
    case "refrigerator":
      return "Fridge";
    case "freezer":
      return "Freezer";
    case "pantry":
    case "dry pantry":
      return "Dry Pantry";
    default:
      return "Other Storage";
  }
}
