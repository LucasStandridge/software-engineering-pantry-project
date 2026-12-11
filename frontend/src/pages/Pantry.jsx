import { getStorageSection } from "../lib/pantryStorage.js";
import { Link } from "react-router-dom";
import { useEffect, useState } from 'react';
import './pantry.css';
import { supabase } from '../lib/supabase.js';
import FoodAutocomplete from "../FoodAutocomplete.jsx";
import { authenticatedFetch } from "../lib/authenticatedFetch.js";
import EditItemForm from "../EditItemForm.jsx";
import { toPantryItem } from "../lib/pantryItem.js";

const storageAreas = [
  { name: 'Fridge', icon: '🧊' },
  { name: 'Freezer', icon: '❄️' },
  { name: 'Dry Pantry', icon: '🫙' },
];
const demoGroceries = [
  {
    item_id: "demo-1",
    name: "Milk",
    quantity: 1,
    expires: "2026-12-10",
    storage_location: "Fridge",
    icon: "🥛",
  },
  {
    item_id: "demo-2",
    name: "Eggs",
    quantity: 12,
    expires: "2026-12-15",
    storage_location: "Fridge",
    icon: "🥚",
  },
  {
    item_id: "demo-3",
    name: "Apples",
    quantity: 6,
    expires: "2026-12-20",
    storage_location: "Dry Pantry",
    icon: "🍎",
  },
];
export default function Pantry() {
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

  if (session === undefined) {
    return <p>Loading pantry...</p>;
  }

  return (
    <PantryContent
      key={session?.access_token || "guest"}
      userId={session?.user?.id ?? null}
    />
  );
}

function PantryContent({ userId }) {
  const [groceries, setGroceries] = useState([]);
  const [error, setError] = useState('');
  const [showAddForm, setShowAddForm] = useState(false);
  const [showLoginPrompt, setShowLoginPrompt] = useState(false);
  const [newItem, setNewItem] = useState('');
  const [expirationDate, setExpirationDate] = useState('');
  const [quantity, setQuantity] = useState(1);
  const [unit, setUnit] = useState('each');
  const [storageLocation, setStorageLocation] = useState('Dry Pantry');
  const [category, setCategory] = useState('Other');
  const [lifecycleItem, setLifecycleItem] = useState(null);
  const [lifecycleType, setLifecycleType] = useState("consumed");
  const [lifecycleQuantity, setLifecycleQuantity] = useState("");
  const [lifecycleBusy, setLifecycleBusy] = useState(false);
  const [lifecycleMessage, setLifecycleMessage] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editBusy, setEditBusy] = useState(false);
  const [editError, setEditError] = useState("");

  useEffect(() => {
    if (!userId) {
      setGroceries(demoGroceries);
      setError("");
      return;
    }

    const controller = new AbortController();

    async function loadGroceries() {
      try {
        const { data: { session } } =
          await supabase.auth.getSession();

        if (!session?.access_token ||
            session.user?.id !== userId) {
          throw new Error("Please log in to view your pantry.");
        }

        if (controller.signal.aborted) return;

        const response = await fetch("/api/inventory", {
          headers: {
            Authorization: `Bearer ${session.access_token}`,
          },
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error("Failed to load inventory");
        }

        const data = await response.json();

        if (controller.signal.aborted) return;

        setGroceries(data.items.map(toPantryItem));

        setError("");
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err.message);
        }
      }
    }

    loadGroceries();

    return () => controller.abort();
  }, [userId]);




  const openLifecycleForm = (item, eventType) => {
    if (!userId) {
      setShowLoginPrompt(true);
      return;
    }

    setError("");
    setLifecycleMessage("");
    setEditingId(null);
    setLifecycleItem({ ...item, ownerId: userId });
    setLifecycleType(eventType);
    setLifecycleQuantity(String(item.quantity));
  };

    const openEditForm = (item) => {
    if (!userId) {
      setShowLoginPrompt(true);
      return;
    }

    setError("");
    setEditError("");
    setLifecycleMessage("");
    setLifecycleItem(null);
    setEditingId(item.item_id);
  };

  const saveItemChanges = async (itemId, changes) => {
    if (editBusy) return;

    if (Object.keys(changes).length === 0) {
      setEditingId(null);
      return;
    }

    setEditBusy(true);
    setEditError("");

    try {
      const { data: { session } } = await supabase.auth.getSession();

      if (!session?.access_token || session.user?.id !== userId) {
        throw new Error("Your session has changed. Please try again.");
      }

      const response = await authenticatedFetch(
        session.access_token,
        `/api/inventory/${itemId}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(changes),
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(data.error?.message || "Could not save changes.");
      }

      const updated = toPantryItem(data.item);

      setGroceries(previous =>
        previous.map(item => item.item_id === itemId ? updated : item)
      );
      setEditingId(null);
      setLifecycleMessage(`Saved changes to ${updated.name}.`);
    } catch (err) {
      setEditError(err.message);
    } finally {
      setEditBusy(false);
    }
  };
  
  const submitLifecycleEvent = async (event) => {
    event.preventDefault();

    if (!lifecycleItem || lifecycleBusy) return;

    const amount = Number(lifecycleQuantity);

    if (
      !Number.isFinite(amount) ||
      amount <= 0 ||
      amount > lifecycleItem.quantity
    ) {
      setError("Enter a valid available quantity.");
      return;
    }

    setLifecycleBusy(true);
    setError("");

    try {
      const { data: { session } } = await supabase.auth.getSession();

      if (
        !session?.access_token ||
        session.user.id !== userId ||
        session.user.id !== lifecycleItem.ownerId
      ) {
        throw new Error("Your session has changed. Please try again.");
      }

      const response = await authenticatedFetch(
        session.access_token,
        `/api/inventory/${lifecycleItem.item_id}/lifecycle`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            event_type: lifecycleType,
            quantity: lifecycleQuantity,
          }),
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          typeof data.error === "string"
            ? data.error
            : data.error?.message || "Could not update inventory."
        );
      }

      const { data: { session: currentSession } } =
        await supabase.auth.getSession();

      if (currentSession?.user?.id !== session.user.id) return;

      setGroceries(previous =>
        previous.flatMap(item => {
          if (item.item_id !== lifecycleItem.item_id) return [item];

          return data.item_removed
            ? []
            : [{ ...item, quantity: data.remaining_quantity }];
        })
      );

      setLifecycleMessage(
        lifecycleType === "correction"
          ? "Inventory correction recorded."
          : `Recorded ${amount} ${lifecycleItem.unit || "each"} as ${lifecycleType}.`
      );

      setLifecycleItem(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLifecycleBusy(false);
    }
  };



  return (
    <div className="pantry-dashboard">
      <main className="pantry-main">
        <div className="pantry-heading">
          <h1>My Pantry.</h1>
          {userId === null && (
            <p className="demo-notice">
              🧺 Demo Mode — Explore sample groceries.
              Log in to manage your own pantry.
            </p>
          )}
          <button
            type="button"
            onClick={async () => {
                const { data: { session } } = await supabase.auth.getSession();

                if (!session?.user || session.user.id !== userId) {
                  setShowLoginPrompt(true);
                  return;
                }

                setError("");
                setShowAddForm(true);
              }}
          >
            + Add to Pantry
          </button>
          {showAddForm && (
<form className="add-pantry-form" onSubmit={async (e) => {
  e.preventDefault();




try {
  const { data: { session } } = await supabase.auth.getSession();

  if (!session?.access_token || session.user?.id !== userId) {
    setError("Please log in to add groceries.");
    return;
  }

  const response = await fetch('/api/inventory', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${session.access_token}`
    },
    body: JSON.stringify({
      name: newItem.trim(),
      quantity,
      unit,
      storage_location: storageLocation,
      category,
      expiration_date: expirationDate || null
    })
  });

    if (!response.ok) {
      throw new Error('Failed to save item');
    }

    const updated = await fetch('/api/inventory', {
      headers: {
        Authorization: `Bearer ${session.access_token}`
      }
    });

    if (!updated.ok) {
      throw new Error('Failed to refresh pantry');
    }

    const data = await updated.json();

    setGroceries(data.items.map(toPantryItem));

    setNewItem('');
    setExpirationDate('');
    setShowAddForm(false);
    setError('');
  } catch (err) {
    setError(err.message);
    alert(err.message);
  }
}}>

  {error && (
  <div className="pantry-error" role="alert">
    ⚠️ {error}
  </div>
)}

  <FoodAutocomplete
      value={newItem}
      onChange={setNewItem}
      placeholder="Enter grocery name"
  />

<label>
  Expiration Date
  <input
    type="date"
    value={expirationDate}
    onChange={(e) => setExpirationDate(e.target.value)}
  />
</label>

<label>
  Quantity
  <input
    type="number"
    min="1"
    step="1"
    value={quantity}
    onChange={(e) => setQuantity(Number(e.target.value))}
    required
  />
</label>

  <label>
  Unit
  <select
    value={unit}
    onChange={(e) => setUnit(e.target.value)}
  >
    <option value="each">Each</option>
    <option value="lbs">Pounds (lbs)</option>
    <option value="oz">Ounces (oz)</option>
    <option value="g">Grams (g)</option>
    <option value="kg">Kilograms (kg)</option>
    <option value="cups">Cups</option>
    <option value="bottles">Bottles</option>
    <option value="cans">Cans</option>
  </select>
</label>

  Storage Location

<div className="storage-picker">
  <span className="storage-picker-label">
    Storage Location
  </span>

  <div className="storage-options">
    {[
      { value: "Fridge", label: "Fridge", icon: "🧊" },
      { value: "Freezer", label: "Freezer", icon: "❄️" },
      { value: "Dry Pantry", label: "Pantry", icon: "🫙" },
    ].map((option) => (
      <button
        key={option.value}
        type="button"
        className={`storage-option ${
          storageLocation === option.value ? "selected" : ""
        }`}
        onClick={() => setStorageLocation(option.value)}
        aria-pressed={storageLocation === option.value}
      >
        <span className="storage-option-icon">
          {option.icon}
        </span>
        <span>{option.label}</span>
      </button>
    ))}
  </div>
</div>


  <label>
  Category
  <select
    value={category}
    onChange={(e) => setCategory(e.target.value)}
  >
    <option value="Other">Other</option>
    <option value="Produce">Produce</option>
    <option value="Dairy">Dairy</option>
    <option value="Meat">Meat & Seafood</option>
    <option value="Grains">Grains & Bread</option>
    <option value="Frozen">Frozen Foods</option>
    <option value="Canned">Canned Goods</option>
    <option value="Beverages">Beverages</option>
    <option value="Snacks">Snacks</option>
    <option value="Condiments">Condiments</option>
  </select>
</label>
              <button type="submit">Save Item</button>

              <button
                type="button"
                onClick={() => setShowAddForm(false)}
              >
                Cancel
              </button>
            </form>
          )}
        </div>

        {error && !showAddForm && (
          <p className="pantry-error" role="alert">{error}</p>
        )}

        {lifecycleMessage && (
          <p className="lifecycle-message" role="status">
            {lifecycleMessage}
          </p>
        )}

        {userId && lifecycleItem?.ownerId === userId && (
          <form
            className="lifecycle-form"
            onSubmit={submitLifecycleEvent}
          >
            <h3>Update {lifecycleItem.name}</h3>
            <p>
              Available: {lifecycleItem.quantity}
              {" "}{lifecycleItem.unit || "each"}
            </p>

            <label>
              Action
              <select
                value={lifecycleType}
                disabled={lifecycleBusy}
                onChange={e => setLifecycleType(e.target.value)}
              >
                <option value="consumed">Consumed</option>
                <option value="wasted">Wasted</option>
                <option value="correction">Inventory correction</option>
              </select>
            </label>

            <label>
              Quantity to remove
              <input
                type="number"
                min="0.01"
                max={lifecycleItem.quantity}
                step="0.01"
                value={lifecycleQuantity}
                disabled={lifecycleBusy}
                onChange={e => setLifecycleQuantity(e.target.value)}
                required
              />
            </label>

            <div className="lifecycle-actions">
              <button type="submit" disabled={lifecycleBusy}>
                {lifecycleBusy ? "Saving..." : "Confirm"}
              </button>
              <button
                type="button"
                disabled={lifecycleBusy}
                onClick={() => setLifecycleItem(null)}
              >
                Cancel
              </button>
            </div>
          </form>
        )}

        <div className="pantry-storage-sections">
  {[
    ...storageAreas,
    ...(groceries.some(
      (item) => getStorageSection(item.storage_location) === "Other Storage"
    ) ? [{ name: "Other Storage", icon: "📦" }] : []),
  ].map((area) => {
    const areaItems = groceries.filter(
      (item) => getStorageSection(item.storage_location) === area.name
    );

    return (
      <section className="pantry-storage-section" key={area.name}>
        <div className="pantry-storage-header">
          <div className="pantry-storage-title">
            <span>{area.icon}</span>
            <h2>{area.name}</h2>
          </div>

          <span className="pantry-storage-count">
            {areaItems.length} {areaItems.length === 1 ? "item" : "items"}
          </span>
        </div>

        {areaItems.length === 0 ? (
          <p className="pantry-storage-empty">
            No items stored here yet.
          </p>
        ) : (
          <div className="pantry-storage-list">
            {areaItems.map((item) => (
              <div className="pantry-storage-row" key={item.item_id}>
                <span className="pantry-storage-item-icon">
                  {item.icon || "🛒"}
                </span>

                <div className="pantry-storage-item-details">
                  <h3>{item.name}</h3>
                  <p>Quantity: {item.quantity} {item.unit || "each"}</p>
                  <small>Expires: {item.expires}</small>
                </div>

                <div className="pantry-item-actions">
                  <button
                    type="button"
                    className="edit-pantry-item"
                    disabled={editBusy || lifecycleBusy}
                    aria-expanded={editingId === item.item_id}
                    onClick={() => openEditForm(item)}
                  >
                    ✏️ Edit
                  </button>

{userId && (
  <div className="lifecycle-actions">
    {[
      ["consumed", "Consume"],
      ["wasted", "Waste"],
      ["correction", "Correct"],
    ].map(([type, label]) => (
      <button
        key={type}
        type="button"
        disabled={lifecycleBusy || editBusy}
        onClick={() => openLifecycleForm(item, type)}
      >
        {label}
      </button>
    ))}
  </div>
)}
    {!userId && (
      <button
        type="button"
        className="remove-pantry-item"
        onClick={() => setShowLoginPrompt(true)}
      >
        Manage item
      </button>
    )}

                </div>
                    {userId && editingId === item.item_id && (
                  <EditItemForm
                    item={item}
                    busy={editBusy}
                    error={editError}
                    onSave={(changes) => saveItemChanges(item.item_id, changes)}
                    onCancel={() => setEditingId(null)}
                  />
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    );
  })}
</div>

        <h2>Expiring Soon</h2>
        <div className="expiring-list">
          {groceries
            .filter((item) => {
              if (!item.expires || item.expires === 'Not set') return false;

              const expiration = new Date(item.expires);
              if (Number.isNaN(expiration.getTime())) return false;

              const daysLeft = (expiration - new Date()) / 86400000;

              return daysLeft >= 0 && daysLeft <= 7;
            })
            .map((item) => (
            <div key={item.name}>
              <strong>{item.name}</strong>
              <span>{item.expires}</span>
            </div>
          ))}
        </div>
      </main>

      {showLoginPrompt && (
        <div className="login-prompt-overlay">
          <div
            className="login-prompt-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="login-prompt-title"
          >
            <h2 id="login-prompt-title">🔒 Want to use My Pantry?</h2>

            <p>
              Log in or create an account to add, edit,
              or remove pantry items.
            </p>

            <div className="login-prompt-actions">
              <Link to="/login">Sign In / Sign Up</Link>

              <button
                type="button"
                onClick={() => setShowLoginPrompt(false)}
              >
                Maybe Later
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
