import test from "node:test";
import assert from "node:assert/strict";
import { getStorageSection } from "../src/lib/pantryStorage.js";

test("refrigerator aliases map to Fridge", () => {
  for (const value of ["Fridge", "fridge", "Refrigerator", " FRIDGE "]) {
    assert.equal(getStorageSection(value), "Fridge");
  }
});

test("freezer locations remain visible", () => {
  assert.equal(getStorageSection("FREEZER"), "Freezer");
});

test("pantry aliases map to Dry Pantry", () => {
  for (const value of ["Pantry", "pantry", "Dry Pantry"]) {
    assert.equal(getStorageSection(value), "Dry Pantry");
  }
});

test("unrecognized locations remain visible", () => {
  for (const value of ["Cupboard", "Garage", "", null, undefined]) {
    assert.equal(getStorageSection(value), "Other Storage");
  }
});
