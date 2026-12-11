import test from "node:test";
import assert from "node:assert/strict";
import { getItemChanges, toEditDraft, toPantryItem } from "../src/lib/pantryItem.js";

const item = toPantryItem({
  item_id: 1,
  name: "Milk",
  quantity: 1.5,
  unit: "bottles",
  category: "Dairy",
  storage_location: "Fridge",
  expiration_date: "2026-12-20",
});

test("an untouched form produces no changes", () => {
  assert.deepEqual(getItemChanges(item, toEditDraft(item)), {});
});

test("only changed fields are sent, with text trimmed", () => {
  const draft = { ...toEditDraft(item), name: " Oat Milk ", quantity: "2" };

  assert.deepEqual(getItemChanges(item, draft), {
    name: "Oat Milk",
    quantity: "2",
  });
});

test("clearing the expiration date sends null", () => {
  const draft = { ...toEditDraft(item), expiration_date: "" };

  assert.deepEqual(getItemChanges(item, draft), { expiration_date: null });
});

test("an item without a date starts with an empty date field", () => {
  const undated = { ...item, expires: "Not set" };

  assert.equal(toEditDraft(undated).expiration_date, "");
  assert.deepEqual(getItemChanges(undated, toEditDraft(undated)), {});
});