
import { useEffect, useState } from "react";

export default function FoodAutocomplete({
  value,
  onChange,
  onSelect,
  placeholder = "Start typing a food...",
}) {
  const [matches, setMatches] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const query = value.trim();

    if (query.length < 3) {
      setMatches([]);
      setError("");
      setLoading(false);
      return;
    }

    const controller = new AbortController();

    const timer = setTimeout(async () => {
      setLoading(true);
      setError("");

      try {
        const response = await fetch(
          `/api/foods/search?q=${encodeURIComponent(query)}`,
          { signal: controller.signal }
        );

        if (!response.ok) {
          throw new Error("Food suggestions unavailable");
        }

        const data = await response.json();

        if (!controller.signal.aborted) {
          setMatches((data.foods || []).slice(0, 6));
        }
      } catch (err) {
        if (err.name !== "AbortError") {
          setMatches([]);
          setError("Suggestions unavailable. You can type manually.");
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }, 350);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [value]);

  function selectFood(food) {
    setMatches([]);
    onChange(food.description);
    onSelect?.(food);
  }

  return (
    <div style={{ position: "relative", width: "100%" }}>
      <input
        type="text"
        value={value}
        placeholder={placeholder}
        onChange={(e) => {
          onChange(e.target.value);
          onSelect?.(null);
        }}
        autoComplete="off"
        style={{
          width: "100%",
          boxSizing: "border-box",
          padding: "10px",
        }}
      />

      {loading && (
        <small>Searching foods...</small>
      )}

      {error && (
        <small role="status">{error}</small>
      )}

      {matches.length > 0 && (
        <ul style={{
          position: "absolute",
          top: "100%",
          left: 0,
          right: 0,
          background: "white",
          border: "1px solid #ddd",
          borderRadius: "8px",
          padding: "4px",
          margin: 0,
          listStyle: "none",
          maxHeight: "240px",
          overflowY: "auto",
          zIndex: 1000,
          boxShadow: "0 6px 18px rgba(0,0,0,.12)",
        }}>
          {matches.map((food) => (
            <li key={food.fdc_id}>
              <button
                type="button"
                onClick={() => selectFood(food)}
                style={{
                  display: "block",
                  width: "100%",
                  padding: "10px",
                  textAlign: "left",
                  background: "white",
                  color: "#222",
                  border: "none",
                  cursor: "pointer",
                }}
              >
                {food.description}
                {food.brand ? ` — ${food.brand}` : ""}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
