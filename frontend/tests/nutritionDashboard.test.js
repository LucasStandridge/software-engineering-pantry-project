import test from "node:test";
import assert from "node:assert/strict";
import {
  barPercent,
  countStatuses,
  formatNutrient,
  getNutrient,
  pickExtreme,
  sortItemsByNutrient,
} from "../src/lib/nutritionDashboard.js";

const cheese = {
  name: "Cheese",
  status: "ok",
  nutrition: { calories: 400, protein: 25, total_sugars: 0, fat: 33 },
};
const apple = {
  name: "Apple",
  status: "ok",
  nutrition: { calories: 52, protein: 0.3, total_sugars: 10.4, fat: null },
};
const mystery = { name: "Mystery", status: "not_found", nutrition: null };
const flaky = { name: "Flaky", status: "unavailable", nutrition: null };

const items = [apple, mystery, cheese, flaky];

test("getNutrient keeps zero and rejects missing values", () => {
  assert.equal(getNutrient(cheese, "total_sugars"), 0);
  assert.equal(getNutrient(apple, "fat"), null);
  assert.equal(getNutrient(mystery, "calories"), null);
  assert.equal(getNutrient(undefined, "calories"), null);
});

test("sorting descending puts items without data last", () => {
  const names = sortItemsByNutrient(items, "calories").map(i => i.name);

  assert.deepEqual(names, ["Cheese", "Apple", "Mystery", "Flaky"]);
});

test("sorting ascending still puts items without data last", () => {
  const names = sortItemsByNutrient(items, "calories", "asc").map(i => i.name);

  assert.deepEqual(names, ["Apple", "Cheese", "Mystery", "Flaky"]);
});

test("sorting does not change the original array", () => {
  const copy = [...items];

  sortItemsByNutrient(items, "protein");

  assert.deepEqual(items, copy);
});

test("pickExtreme finds highest and lowest values", () => {
  assert.equal(pickExtreme(items, "protein", "desc").name, "Cheese");
  assert.equal(pickExtreme(items, "total_sugars", "asc").name, "Cheese");
});

test("pickExtreme returns null when nothing has a value", () => {
  assert.equal(pickExtreme([mystery, flaky], "calories"), null);
  assert.equal(pickExtreme([], "calories"), null);
  assert.equal(pickExtreme([apple], "fat"), null);
});

test("countStatuses totals each lookup status", () => {
  assert.deepEqual(countStatuses(items), {
    total: 4,
    ok: 2,
    not_found: 1,
    unavailable: 1,
  });
});

test("barPercent is relative to the largest value", () => {
  assert.equal(barPercent(items, "calories", cheese), 100);
  assert.equal(barPercent(items, "calories", apple), 13);
  assert.equal(barPercent(items, "calories", mystery), 0);
});

test("barPercent is 0 when every value is 0", () => {
  assert.equal(barPercent([cheese], "total_sugars", cheese), 0);
});

test("formatNutrient rounds to one decimal and handles missing", () => {
  const nutrient = { unit: "g" };

  assert.equal(formatNutrient(21.05, nutrient), "21.1 g");
  assert.equal(formatNutrient(0, nutrient), "0 g");
  assert.equal(formatNutrient(null, nutrient), "—");
});