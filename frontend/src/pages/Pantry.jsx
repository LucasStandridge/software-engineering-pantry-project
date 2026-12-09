import { useEffect, useState } from 'react';
import './pantry.css';
import { supabase } from '../lib/supabase.js';
import FoodAutocomplete from "../FoodAutocomplete.jsx";
import { useOutletContext } from "react-router-dom";
import { Link } from "react-router-dom";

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
  const { user } = useOutletContext();
  const userId = user?.id ?? null;

  useEffect(() => {
    // Wait until Supabase finishes checking login status.
    if (userId === undefined) return;

    // Visitors see sample groceries only.
    if (!userId) {
      setGroceries(demoGroceries);
      setError("");
      return;
      }

    async function loadGroceries() {
      try {
        const { data: { session } } = await supabase.auth.getSession();

          if (!session?.access_token) {
            throw new Error("Please log in to view your pantry.");
          }

          const response = await fetch("/api/inventory", {
            headers: {
              Authorization: `Bearer ${session.access_token}`,
            },
          });

        if (!response.ok) {
            throw new Error("Failed to load inventory");
          }

          const data = await response.json();

          setGroceries(
            data.items.map((item) => ({
              item_id: item.item_id,
              name: item.name,
              quantity: item.quantity,
              expires: item.expiration_date || "Not set",
              storage_location: item.storage_location,
              icon: "🛒",
            }))
          );

          setError("");
        } catch (err) {
          setError(err.message);
        }
      }

  loadGroceries();
}, [userId]);



  useEffect(() => {
    async function loadGroceries() {
      try {
        const response = await fetch('/api/inventory');
        if (!response.ok) {
          throw new Error('Failed to load inventory');
        }

        const data = await response.json();

        setGroceries(
          data.items.map((item) => ({
            item_id: item.item_id,
            name: item.name,
            quantity: item.quantity,
            expires: item.expiration_date || 'Not set',
            storage_location: item.storage_location,
            icon: '🛒',
          }))
        );
      } catch (err) {
        setError(err.message);
      }
    }

    loadGroceries();
  }, []);
    const removePantryItem = async (itemId) => {
      if (!userId) {
      setShowLoginPrompt(true);
      return;
      }

    if (!window.confirm("Remove this item from your pantry?")) return;

  try {
  const { data: { session } } = await supabase.auth.getSession();

  if (!session?.access_token) {
    setError("Please log in to remove groceries.");
    return;
  }

  const response = await fetch(`/api/inventory/${itemId}`, {
    method: "DELETE",
    headers: {
      Authorization: `Bearer ${session.access_token}`,
    },
  });


    if (!response.ok) {
      throw new Error("Could not remove item");
    }

    setGroceries((previous) =>
      previous.filter((item) => item.item_id !== itemId)
    );

    setError("");
  } catch (err) {
    setError(err.message);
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

                if (!session?.user) {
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

  if (!session?.access_token) {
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

    setGroceries(data.items.map((item) => ({
      item_id: item.item_id,
      name: item.name,
      quantity: item.quantity,
      expires: item.expiration_date || 'Not set',
      storage_location: item.storage_location,
      icon: '🛒'
    })));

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


<div className="pantry-storage-sections">
  {storageAreas.map((area) => {
    const areaItems = groceries.filter(
      (item) => item.storage_location === area.name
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
                  <p>Quantity: {item.quantity}</p>
                  <small>Expires: {item.expires}</small>
                </div>

                <div className="pantry-item-actions">
                  <button
                    type="button"
                    className="edit-pantry-item"
                    disabled
                    title="Editing coming soon"
                  >
                    ✏️ Edit
                  </button>

                  <button
                    type="button"
                    className="remove-pantry-item"
                    onClick={() => removePantryItem(item.item_id)}
                  >
                    🗑️ Remove
                  </button>
                </div>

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
