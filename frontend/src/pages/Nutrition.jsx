import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../lib/supabase.js";
import { authenticatedFetch } from "../lib/authenticatedFetch.js";
import {
  NUTRIENTS,
  barPercent,
  countStatuses,
  formatNutrient,
  getNutrient,
  pickExtreme,
  sortItemsByNutrient,
} from "../lib/nutritionDashboard.js";
import "./nutrition.css";

function MetricCard({ label, item, nutrient }) {
  return (
    <article className="nutrition-metric">
      <p>{label}</p>
      <strong>{item ? item.name : "—"}</strong>
      <small>
        {item
          ? `${formatNutrient(
              getNutrient(item, nutrient.key),
              nutrient
            )} per 100g`
          : "No data yet"}
      </small>
    </article>
  );
}

function StatusCell({ item }) {
  if (item.status === "not_found") {
    return <span className="nutrition-status">No match found</span>;
  }

  return <span className="nutrition-status">Lookup unavailable</span>;
}

function NutritionContent({ token }) {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [sortKey, setSortKey] = useState("calories");
  const [direction, setDirection] = useState("desc");

  useEffect(() => {
    let active = true;
    const controller = new AbortController();

    async function loadNutrition() {
      try {
        const response = await authenticatedFetch(
          token,
          "/api/inventory/nutrition",
          {
            signal: controller.signal,
            cache: "no-store",
          }
        );

        if (!response.ok) {
          throw new Error("Could not load nutrition information.");
        }

        const data = await response.json();

        if (active) setItems(data.items);
      } catch (err) {
        if (active && err.name !== "AbortError") {
          setError(err.message);
        }
      }
    }

    loadNutrition();

    return () => {
      active = false;
      controller.abort();
    };
  }, [token, attempt]);

  if (error) {
    return (
      <section className="nutrition-panel">
        <p role="alert">{error}</p>
        <button
          type="button"
          onClick={() => {
            setError("");
            setItems(null);
            setAttempt(previous => previous + 1);
          }}
        >
          Try Again
        </button>
      </section>
    );
  }

  if (!items) {
    return <p role="status">Looking up nutrition for your pantry...</p>;
  }

  if (items.length === 0) {
    return (
      <section className="nutrition-panel">
        <h2>Your Pantry Is Empty</h2>
        <p>Add food to your pantry to see its nutrition here.</p>
        <Link to="/pantry">Visit My Pantry</Link>
      </section>
    );
  }

  const counts = countStatuses(items);
  const sorted = sortItemsByNutrient(items, sortKey, direction);
  const sortedNutrient = NUTRIENTS.find(entry => entry.key === sortKey);

  return (
    <>
      <div className="nutrition-metrics">
        <MetricCard
          label="Most Calories"
          item={pickExtreme(items, "calories", "desc")}
          nutrient={NUTRIENTS.find(entry => entry.key === "calories")}
        />

        <MetricCard
          label="Most Protein"
          item={pickExtreme(items, "protein", "desc")}
          nutrient={NUTRIENTS.find(entry => entry.key === "protein")}
        />

        <MetricCard
          label="Least Sugar"
          item={pickExtreme(items, "total_sugars", "asc")}
          nutrient={NUTRIENTS.find(entry => entry.key === "total_sugars")}
/>
        <article className="nutrition-metric">
          <p>Foods Matched</p>
          <strong>{counts.ok} of {counts.total}</strong>
          <small>
            {counts.not_found + counts.unavailable === 0
              ? "Every item has nutrition data"
              : `${counts.not_found} without a match, ${counts.unavailable} unavailable`}
          </small>
        </article>
      </div>

      <section className="nutrition-panel">
        <h2>Nutrition per 100g</h2>

        <div className="nutrition-controls">
          <label>
            Sort by{" "}
            <select
              value={sortKey}
              onChange={event => setSortKey(event.target.value)}
            >
              {NUTRIENTS.map(entry => (
                <option key={entry.key} value={entry.key}>
                  {entry.label}
                </option>
              ))}
            </select>
          </label>

          <label>
            Order{" "}
            <select
              value={direction}
              onChange={event => setDirection(event.target.value)}
            >
              <option value="desc">Highest first</option>
              <option value="asc">Lowest first</option>
            </select>
          </label>
        </div>

        <div className="nutrition-table-wrapper">
          <table className="nutrition-table">
            <thead>
              <tr>
                <th>Item</th>
                <th>Quantity</th>
                {NUTRIENTS.map(entry => (
                  <th key={entry.key}>{entry.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map(item => (
                <tr key={item.item_id}>
                  <td>
                    <strong>{item.name}</strong>
                    {item.status === "ok" && item.canonical_name && (
                      <small>Matched: {item.canonical_name}</small>
                    )}
                  </td>
                  <td>{item.quantity} {item.unit}</td>

                  {item.status === "ok" ? (
                    NUTRIENTS.map(entry => (
                      <td key={entry.key}>
                        {formatNutrient(
                          getNutrient(item, entry.key),
                          entry
                        )}
                        {entry.key === sortKey && (
                          <div
                            className="nutrition-bar"
                            aria-hidden="true"
                          >
                            <span
                              style={{
                                width: `${barPercent(items, sortKey, item)}%`,
                              }}
                            />
                          </div>
                        )}
                      </td>
                    ))
                  ) : (
                    <td colSpan={NUTRIENTS.length}>
                      <StatusCell item={item} />
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <small>
          Sorted by {sortedNutrient.label.toLowerCase()}. Items without data
          are listed last.
        </small>
      </section>

      <p className="nutrition-note">
        Values are per 100g of each food, not totals for what is in your
        pantry. Foods are matched to USDA FoodData Central by name, so check
        the "Matched" name under each item: the closest USDA entry is not
        always the same food.
      </p>
    </>
  );
}

export default function Nutrition() {
  const [session, setSession] = useState(undefined);

  useEffect(() => {
    let active = true;
    let authEventReceived = false;

    const { data: { subscription } } =
      supabase.auth.onAuthStateChange((_event, nextSession) => {
        authEventReceived = true;
        if (active) setSession(nextSession);
      });

    supabase.auth.getSession()
      .then(({ data }) => {
        if (active && !authEventReceived) {
          setSession(data.session);
        }
      })
      .catch(() => {
        if (active && !authEventReceived) setSession(null);
      });

    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, []);

  return (
    <div className="nutrition-page">
      <header className="nutrition-heading">
        <h1>Pantry Nutrition</h1>
        <p>See how the foods in your pantry compare.</p>
      </header>

      {session === undefined ? (
        <p>Checking your login...</p>
      ) : !session?.access_token ? (
        <section className="nutrition-panel">
          <h2>Know What You Eat</h2>
          <p>Log in to view nutrition information for your pantry.</p>
          <Link to="/login">Log In</Link>
        </section>
      ) : (
        <NutritionContent
          key={session.access_token}
          token={session.access_token}
        />
      )}
    </div>
  );
}