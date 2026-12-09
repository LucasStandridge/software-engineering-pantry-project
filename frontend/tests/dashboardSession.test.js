import test from "node:test";
import assert from "node:assert/strict";
import { getActiveDashboardResult } from "../src/lib/dashboardSession.js";

const userA = {
  token: "token-a",
  summary: {
    total: 2,
    counts: { expired: 1, expiring_soon: 1 },
    items: [{ name: "User A private inventory" }],
  },
  error: "",
};

test("active session receives its own dashboard data", () => {
  assert.deepEqual(
    getActiveDashboardResult("token-a", userA),
    userA
  );
});

test("account switching hides the previous user's data", () => {
  assert.equal(
    getActiveDashboardResult("token-b", userA),
    null
  );
});

test("logout hides previously loaded dashboard data", () => {
  assert.equal(
    getActiveDashboardResult(null, userA),
    null
  );
});

test("uninitialized session cannot access dashboard data", () => {
  assert.equal(
    getActiveDashboardResult(undefined, userA),
    null
  );
});

test("new session with no loaded result returns null", () => {
  assert.equal(
    getActiveDashboardResult("token-b", null),
    null
  );
});

test("token refresh invalidates the previous dashboard result", () => {
  assert.equal(
    getActiveDashboardResult("refreshed-token-a", userA),
    null
  );
});

test("API errors are visible only to the requesting session", () => {
  const failedResult = {
    token: "token-a",
    summary: null,
    error: "Could not load your pantry.",
  };

  assert.deepEqual(
    getActiveDashboardResult("token-a", failedResult),
    failedResult
  );

  assert.equal(
    getActiveDashboardResult("token-b", failedResult),
    null
  );
});
