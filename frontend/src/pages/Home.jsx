import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../lib/supabase.js";
import { getActiveDashboardResult } from "../lib/dashboardSession.js";
import "./home.css";

// Statuses the backend (services/expiration.py) classifies as needing attention:
// expired, or expiring within its warning window (3 days).
const NEEDS_ATTENTION = ["expired", "expiring_soon"];
const MAX_EXPIRING_SHOWN = 5;

function formatDate(value) {
  return new Date(value + "T00:00:00").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export default function Home() {
  // undefined = still checking login, null = logged out, object = logged in
  const [session, setSession] = useState(undefined);
  const [result, setResult] = useState(null);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session));

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) =>
      setSession(nextSession)
    );

    return () => subscription.unsubscribe();
  }, []);

  const token = session?.access_token;

  // Only display results belonging to the active session.
  const activeResult = getActiveDashboardResult(token, result);
  const summary = activeResult?.summary ?? null;
  const error = activeResult?.error ?? "";

  useEffect(() => {
    if (!token) {
      setResult(null);
      return;
    }

    const controller = new AbortController();
    setResult(null);

    fetch("/api/inventory/expiration-summary", {
      headers: { Authorization: `Bearer ${token}` },
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) throw new Error("Could not load your pantry.");
        return response.json();
      })
      .then((data) => {
        if (!controller.signal.aborted) {
          setResult({ token, summary: data, error: "" });
        }
      })
      .catch((err) => {
        if (!controller.signal.aborted && err.name !== "AbortError") {
          setResult({
            token,
            summary: null,
            error: "Could not load your pantry. Refresh the page to try again.",
          });
        }
      });

    return () => controller.abort();
  }, [token]);

  const loggedOut = session === null;
  const loading =
    session === undefined || (Boolean(token) && !summary && !error);

  // What a stat card shows: a placeholder while loading, a dash when there is no data.
  const show = (value) => (loading ? "…" : loggedOut || error ? "—" : value);

  const counts = summary?.counts;

  // The API returns items in ID order, so sort by date here. Expired items
  // have the earliest dates and come first.
  const expiringItems = (summary?.items ?? [])
    .filter((item) => NEEDS_ATTENTION.includes(item.expiration_status))
    .sort((a, b) => a.expiration_date.localeCompare(b.expiration_date))
    .slice(0, MAX_EXPIRING_SHOWN);

  const cards = [
    {
      title: "Pantry Items",
      icon: "📦",
      path: "/pantry",
      value: show(summary?.total),
    },
    { title: "Grocery Lists", icon: "🛒", path: "/grocerylist" },
    {
      title: "Expiring Soon",
      icon: "⏰",
      path: "/expirations",
      value: show(counts?.expiring_soon),
      note: counts?.expired > 0 ? `${counts.expired} expired` : null,
    },
    { title: "Recipes", icon: "📖", path: "/recipes" },
  ];

  let expiringContent;
  if (loggedOut) {
    expiringContent = (
      <p>
        Log in to see what is about to expire. <Link to="/login">Log in →</Link>
      </p>
    );
  } else if (error) {
    expiringContent = <p role="alert">{error}</p>;
  } else if (loading) {
    expiringContent = <p>Loading your pantry…</p>;
  } else if (expiringItems.length === 0) {
    expiringContent = <p>Nothing is expiring soon.</p>;
  } else {
    expiringContent = (
      <ul className="dashboard-expiring-list">
        {expiringItems.map((item) => (
          <li
            key={item.item_id}
            className={`dashboard-expiring-item ${item.expiration_status}`}
          >
            <strong>{item.name}</strong>
            <span>
              {item.expiration_status === "expired" ? "Expired " : "Expires "}
              {formatDate(item.expiration_date)}
            </span>
          </li>
        ))}
      </ul>
    );
  }

  return (
    <div className="dashboard">
      <div className="dashboard-heading">
        <h2>Your Dashboard</h2>
        <p>Everything happening in your kitchen, all in one place.</p>
      </div>

      <div className="expiration-summary-cards">
  {[
    {
      key: "expired",
      title: "Expired",
      color: "#dc2626",
      background: "#fef2f2",
    },
    {
      key: "expiring_soon",
      title: "Expiring Soon",
      color: "#d97706",
      background: "#fffbeb",
    },
    {
      key: "fresh",
      title: "Fresh",
      color: "#16a34a",
      background: "#f0fdf4",
    },
    {
      key: "unknown",
      title: "No Expiration Date",
      color: "#64748b",
      background: "#f1f5f9",
    },
  ].map((category) => (
    <Link
      key={category.key}
      to="/expirations"
      className="expiration-summary-card"
      style={{
        background: category.background,
        borderColor: "#e2e8f0",
        textDecoration: "none",
      }}
    >
      <span style={{ color: category.color }}>
        {category.title}
      </span>

      <strong style={{ color: category.color }}>
        {show(counts?.[category.key] ?? 0)}
      </strong>
    </Link>
  ))}
</div>

      <div className="dashboard-stats">
        {cards.map((card) => (
          <Link to={card.path} className="dashboard-stat" key={card.title}>
            <span className="dashboard-stat-icon">{card.icon}</span>
            <h3>{card.title}</h3>
            {card.value !== undefined && (
              <span className="dashboard-stat-value">{card.value}</span>
            )}
            {card.note && (
              <span className="dashboard-stat-note">{card.note}</span>
            )}
            <span className="dashboard-stat-link">View details →</span>
          </Link>
        ))}
      </div>

      <section className="dashboard-section">
        <h3>Quick Actions</h3>
        <div className="dashboard-actions">
          <Link to="/pantry" className="dashboard-action">
            + Add Pantry Item
          </Link>
          <Link to="/grocerylist" className="dashboard-action">
            + Create Grocery List
          </Link>
        </div>
      </section>

      <div className="dashboard-panels">
        <section className="dashboard-section">
          <h3>🛒 Your Grocery Lists</h3>
          <p>Your saved grocery lists will appear here.</p>
          <Link to="/grocerylist">View Grocery Lists →</Link>
        </section>

        <section className="dashboard-section">
          <h3>⏰ Expiring Soon</h3>
          {expiringContent}
          <Link to="/expirations">View all expirations →</Link>
        </section>
      </div>
    </div>
  );
}