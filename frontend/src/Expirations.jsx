import { supabase } from './lib/supabase.js';
import { useEffect, useState } from "react";

const categories = [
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
];

export default function Expirations() {
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  async function loadExpirations() {
    setLoading(true);
    setError("");

    try {

    const { data: { session } } = await supabase.auth.getSession();

    if (!session?.access_token) {
      throw new Error("Please log in to view your expirations.");
    }

    const response = await fetch(
      "/api/inventory/expiration-summary",
      {
        headers: {
          Authorization: `Bearer ${session.access_token}`,
        },
      }
    );


      if (!response.ok) {
        throw new Error("Could not load expiration data.");
      }

      const data = await response.json();

      setItems(data.items || []);
      setCounts(data.counts || {});
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadExpirations();
  }, []);

  const visibleItems =
    filter === "all"
      ? items
      : items.filter(
          (item) => item.expiration_status === filter
        );

  function formatDate(value) {
    if (!value) return "Not set";

    return new Date(value + "T00:00:00").toLocaleDateString(
      "en-US",
      {
        month: "short",
        day: "numeric",
        year: "numeric",
      }
    );
  }

  return (
    <main style={styles.page}>
      <div style={styles.header}>
        <div>
          <h1 style={styles.title}>Expiration Tracker</h1>
          <p style={styles.subtitle}>
            Keep track of your groceries before they go bad.
          </p>
        </div>

        <button
          style={styles.refreshButton}
          onClick={loadExpirations}
          disabled={loading}
        >
          Refresh
        </button>
      </div>

      {error && (
        <p role="alert" style={styles.error}>
          {error}
        </p>
      )}

      <div style={styles.cards}>
        {categories.map((category) => (
          <button
            key={category.key}
            onClick={() =>
              setFilter(
                filter === category.key
                  ? "all"
                  : category.key
              )
            }
            style={{
              ...styles.card,
              background: category.background,
              borderColor:
                filter === category.key
                  ? category.color
                  : "#e2e8f0",
            }}
          >
            <span
              style={{
                ...styles.cardLabel,
                color: category.color,
              }}
            >
              {category.title}
            </span>

            <strong
              style={{
                ...styles.cardNumber,
                color: category.color,
              }}
            >
              {counts[category.key] ?? 0}
            </strong>
          </button>
        ))}
      </div>

      <section style={styles.section}>
        <div style={styles.sectionHeader}>
          <h2 style={styles.sectionTitle}>
            {filter === "all"
              ? "All Inventory"
              : categories.find(
                  (category) => category.key === filter
                )?.title}
          </h2>

          <button
            style={styles.allButton}
            onClick={() => setFilter("all")}
          >
            Show All
          </button>
        </div>

        {loading ? (
          <p>Loading inventory...</p>
        ) : visibleItems.length === 0 ? (
          <p style={styles.empty}>
            No items found in this category.
          </p>
        ) : (
          <div style={styles.itemList}>
            {visibleItems.map((item) => {
              const category = categories.find(
                (entry) =>
                  entry.key === item.expiration_status
              );

              return (
                <div
                  key={item.item_id}
                  style={styles.item}
                >
                  <div>
                    <strong style={styles.itemName}>
                      {item.name}
                    </strong>

                    <p style={styles.itemDetails}>
                      {item.quantity} {item.unit}
                      {" • "}
                      {item.storage_location}
                    </p>
                  </div>

                  <div style={styles.itemRight}>
                    <span
                      style={{
                        ...styles.status,
                        background:
                          category?.background || "#f1f5f9",
                        color:
                          category?.color || "#64748b",
                      }}
                    >
                      {category?.title || "Unknown"}
                    </span>

                    <small style={styles.date}>
                      {formatDate(item.expiration_date)}
                    </small>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </main>
  );
}

const styles = {
  page: {
    padding: "32px",
    width: "100%",
    boxSizing: "border-box",
  },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    flexWrap: "wrap",
    gap: "16px",
  },
  title: {
    fontSize: "30px",
    fontWeight: "700",
    margin: 0,
  },
  subtitle: {
    color: "#64748b",
    marginTop: "8px",
  },
  refreshButton: {
    padding: "10px 18px",
    borderRadius: "8px",
    background: "#166534",
    color: "white",
    border: "none",
    cursor: "pointer",
  },
  cards: {
    display: "grid",
    gridTemplateColumns:
      "repeat(auto-fit, minmax(170px, 1fr))",
    gap: "16px",
    marginTop: "28px",
    marginBottom: "30px",
  },
  card: {
    padding: "22px",
    borderRadius: "12px",
    border: "2px solid #e2e8f0",
    textAlign: "left",
    cursor: "pointer",
  },
  cardLabel: {
    display: "block",
    fontSize: "15px",
    fontWeight: "600",
  },
  cardNumber: {
    display: "block",
    fontSize: "36px",
    marginTop: "12px",
  },
  section: {
    background: "white",
    border: "1px solid #e2e8f0",
    borderRadius: "12px",
    padding: "24px",
  },
  sectionHeader: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: "20px",
  },
  sectionTitle: {
    fontSize: "20px",
    margin: 0,
  },
  allButton: {
    background: "transparent",
    border: "none",
    color: "#166534",
    cursor: "pointer",
    fontWeight: "600",
  },
  itemList: {
    display: "flex",
    flexDirection: "column",
    gap: "12px",
  },
  item: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    flexWrap: "wrap",
    gap: "12px",
    padding: "16px",
    border: "1px solid #e2e8f0",
    borderRadius: "10px",
  },
  itemName: {
    fontSize: "16px",
  },
  itemDetails: {
    fontSize: "13px",
    color: "#64748b",
    marginTop: "6px",
    marginBottom: 0,
  },
  itemRight: {
    display: "flex",
    flexDirection: "column",
    alignItems: "flex-end",
    gap: "8px",
  },
  status: {
    padding: "5px 10px",
    borderRadius: "20px",
    fontSize: "12px",
    fontWeight: "600",
  },
  date: {
    color: "#64748b",
  },
  empty: {
    padding: "30px",
    textAlign: "center",
    color: "#64748b",
  },
  error: {
    color: "#dc2626",
    marginTop: "16px",
  },
};
