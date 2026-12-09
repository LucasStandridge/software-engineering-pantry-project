
import { Link } from "react-router-dom";
import "./home.css";
import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { supabase } from "../lib/supabase.js";

export default function Home() {    const { user } = useOutletContext();
    const [expiringItems, setExpiringItems] = useState([]);
    const [loadingExpirations, setLoadingExpirations] = useState(false);
    const [expirationCounts, setExpirationCounts] = useState({});
    const [countsError, setCountsError] = useState("");

    useEffect(() => {
      let cancelled = false;

      async function loadExpiringItems() {
        if (!user) {
          setExpiringItems([]);
          return;
        }

        setLoadingExpirations(true);

        try {
          const { data: { session } } = await supabase.auth.getSession();

          if (!session?.access_token) {
            throw new Error("No active session");
          }

          const response = await fetch("/api/inventory", {
            headers: {
              Authorization: `Bearer ${session.access_token}`,
            },
          });

          if (!response.ok) {
            throw new Error("Failed to load pantry inventory");
          }

          const data = await response.json();

          const today = new Date();
          today.setHours(0, 0, 0, 0);

          const upcoming = (data.items ?? [])
            .filter((item) => {
              if (!item.expiration_date) return false;

              const expiration = new Date(
                `${item.expiration_date.slice(0, 10)}T00:00:00`
              );

              const daysLeft = Math.round(
                (expiration - today) / 86400000
              );

              return daysLeft >= 0 && daysLeft <= 7;
            })
            .sort((a, b) =>
              a.expiration_date.localeCompare(b.expiration_date)
            );

          if (!cancelled) setExpiringItems(upcoming);
        } catch (error) {
          console.error("Could not load expiring items:", error);
          if (!cancelled) setExpiringItems([]);
        } finally {
          if (!cancelled) setLoadingExpirations(false);
        }
      }

      loadExpiringItems();

      return () => {
        cancelled = true;
      };
    }, [user]);

  const cards = [
    { title: "Pantry Items", icon: "📦", path: "/pantry" },
    { title: "Grocery Lists", icon: "🛒", path: "/grocerylist" },
    { title: "Expiring Soon", icon: "⏰", path: "/pantry" },
    { title: "Recipes", icon: "📖", path: "/recipes" },
  ];
useEffect(() => {
  let cancelled = false;

  async function loadCounts() {
    if (!user) {
      setExpirationCounts({});
      return;
    }

    try {
      const { data: { session } } = await supabase.auth.getSession();

      if (!session?.access_token) {
        throw new Error("Please log in.");
      }

      const response = await fetch("/api/inventory/expiration-summary", {
        headers: {
          Authorization: `Bearer ${session.access_token}`,
        },
      });

      if (!response.ok) {
        throw new Error("Could not load expiration counts.");
      }

      const data = await response.json();

      if (!cancelled) {
        setExpirationCounts(data.counts || {});
        setCountsError("");
      }
    } catch (error) {
      if (!cancelled) setCountsError(error.message);
    }
  }

  loadCounts();

  return () => {
    cancelled = true;
  };
}, [user]);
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
        {expirationCounts[category.key] ?? 0}
      </strong>
    </Link>
  ))}
</div>

{countsError && <p role="alert">{countsError}</p>}





      <div className="dashboard-stats">
        {cards.map((card) => (
          <Link to={card.path} className="dashboard-stat" key={card.title}>
            <span className="dashboard-stat-icon">{card.icon}</span>
            <h3>{card.title}</h3>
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
      {!user ? (
        <p>Log in to see your expiring pantry items.</p>
      ) : loadingExpirations ? (
        <p>Checking your pantry...</p>
      ) : expiringItems.length === 0 ? (
        <p>No items expiring in the next 7 days.</p>
      ) : (
        <ul>
          {expiringItems.map((item) => (
            <li key={item.item_id}>
              <strong>{item.name}</strong>
              {" — "}
              {item.expiration_date.slice(0, 10)}
            </li>
          ))}
        </ul>
      )}

      <Link to="/pantry">View Pantry →</Link>
    </section>
      </div>
    </div>
  );
}
