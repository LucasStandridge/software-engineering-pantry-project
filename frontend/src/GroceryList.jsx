import { useEffect, useState } from "react";
import { supabase } from "./lib/supabase.js";
import { authenticatedFetch } from "./lib/authenticatedFetch.js";
import './GroceryList.css';

async function fetchItems(token) {
    const response = await authenticatedFetch(token, "/api/items");

    if (!response.ok) {
        throw new Error("Could not load the list");
    }
    const data = await response.json();
    return data.items; 
}

// Inventory routes return errors as {error: {code, message}}, but auth failures
// come back as {error: "text"}. Handle both so an object is never rendered.
function errorMessage(body, fallback) {
    if (typeof body?.error === "string") return body.error;
    return body?.error?.message || fallback;
}

export default function GroceryList() {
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
        return <p>Checking your login...</p>;
    }

    if (!session?.access_token) {
        return <p>Please log in to access your grocery list.</p>;
    }

    return (
        <AuthenticatedGroceryList
            key={session.access_token}
            token={session.access_token}
        />
    );
}

function AuthenticatedGroceryList({ token }) {
    const [items, setItems] = useState([]); // what the list shows
    const [name, setName] = useState("");   // what is typed in the box
    const [error, setError] = useState(""); // message to show, if any
    const [foodMatches, setFoodMatches] = useState([]);
    const [selectedFood, setSelectedFood] = useState(null);
    const [isTransferring, setIsTransferring] = useState(false);

    // TODO: disable the button while a request is in flight. Two quick clicks
    // send two POSTs, and the second one bumps the quantity.
    const postFood = async () => {
        console.log("Posting food")
        setError("");
        try {
            const response = await authenticatedFetch(token, "/api/items", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    name,
                    ...(selectedFood && {
                        data: {
                            fdc_id: selectedFood.fdc_id,
                            canonical_name: selectedFood.description,
                            brand: selectedFood.brand,
                        },
                    }),
                }),
            });

            if (!response.ok) {
                const body = await response.json().catch(() => ({}));
                setError(body.error || "Something went wrong");
                return;
            }

            setName("");
            setSelectedFood(null);
            setFoodMatches([]);
            setItems(await fetchItems(token));
        } catch (err) {
            setError("Could not reach the server");
        }
    };

    const searchFoods = async () => {
        setError("");
        setFoodMatches([]);
        setSelectedFood(null);

        if (!name.trim()) {
            return;
        }

        try {
            const response = await fetch(
                `/api/foods/search?q=${encodeURIComponent(name.trim())}`
            );

            if (!response.ok) {
                setError("Could not search USDA food data");
                return;
            }

            const data = await response.json();
            setFoodMatches(data.foods);
        } catch {
            setError("Could not reach the food search service");
        }
    };

    const updateListItemQuantity = async (item_id, method) => {
        setError("");

        try{
            const response = await authenticatedFetch(token, `/api/items/${item_id}/${method}`, {
                method: "POST",
            });
            
            if (!response.ok) {
                const body = await response.json().catch(() => ({}));
                setError(body.error || "Something went wrong");
                return;
            }
            setItems(await fetchItems(token));
        } catch (err) {
            setError("Could not reach the server");
        }
    };

    const removeListItem = async(item_id) => {
        setError("");

        try{
            const response = await authenticatedFetch(token, `/api/items/${item_id}/delete`,{
                method: "DELETE"
            });

            if(!response.ok) {
                const body = await response.json().catch(() => ({}));
                setError(body.error || "Something went wrong");
                return;
            }
            setItems(await fetchItems(token));
        }catch (err){
            setError("Could not reach the server");
        }
    };

    const toggleItemChecked = async (item_id) => {
        setError("")

        try{
            const response = await authenticatedFetch(token, `/api/items/${item_id}/toggle-checked`,{
                method: "POST"
            });
            if (!response.ok){
                const body = await response.json().catch(() => ({}));
                setError(body.error || "Something went wrong")
                return;
            }
            setItems(await fetchItems(token))
        }catch(err){
            setError("Could not reach server")
        }
    
    }

    const pushItemsToInventory = async () => {
        if (isTransferring) return;

        setError("");
        setIsTransferring(true);

        try {
            const response = await authenticatedFetch(
                token,
                "/api/items/complete",
                { method: "POST" }
            );

            if (!response.ok) {
                const body = await response.json().catch(() => ({}));
                const message = typeof body.error === "string"
                    ? body.error
                    : body.error?.message;

                setError(message || "Could not complete the grocery list.");
                return;
            }
        } catch {
            setError("Could not complete the grocery list.");
        } finally {
            try {
                setItems(await fetchItems(token));
            } catch {
                setError("Could not refresh the grocery list.");
            }

            setIsTransferring(false);
        }
    };

    const handleLocationChange = async (e, item_id) => {
        const newLocation = e.target.value;
        setItems(prev =>
            prev.map(it =>
                it.id === item_id
                    ? { ...it, storage_location: { ...it.storage_location, location: newLocation } }
                    : it
            )
        );
        
        try{
            const response = await authenticatedFetch(token, `/api/items/${item_id}/storage-location`,{
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({location: newLocation})
            });

            if (!response.ok){
                const body = await response.json().catch(() => ({}));
                setError(body.error?.message || "Could not update location");
            }
        }catch(err){
            setError("Could not reach server")
        }
    }
    useEffect(() => {
        let active = true;

        fetchItems(token)
            .then(data => {
                if (active) setItems(data);
            })
            .catch(() => {
                if (active) setError("Could not load the list");
            });

        return () => {
            active = false;
        };
    }, [token]);

    return (
        <section className="grocery-page">
            <h1>Grocery List</h1>

            <div className="grocery-panel">
                <label htmlFor="food_name">Enter a food to add:</label>
                <div className="grocery-entry">
                    <input
                        type="text"
                        id="food_name"
                        name="food_name"
                        placeholder="Enter your food"
                        value={name}
                        onChange={(e) => {
                            setName(e.target.value);
                            setSelectedFood(null);
                            setFoodMatches([]);
                        }}
                    />
                    <button type="button" onClick={searchFoods}>Search USDA</button>
                    <button type="button" className="grocery-primary" name="submit_food" onClick={postFood}>
                        Submit
                    </button>
                </div>

                {foodMatches.length > 0 && (
                    <ul className="grocery-matches">
                        {foodMatches.map((food) => (
                            <li key={food.fdc_id}>
                                <button
                                    type="button"
                                    onClick={() => {
                                        setSelectedFood(food);
                                        setName(food.description);
                                        setFoodMatches([]);
                                    }}
                                >
                                    {food.description}
                                    {food.brand ? ` — ${food.brand}` : ""}
                                </button>
                            </li>
                        ))}
                    </ul>
                )}

                {error && <p className="grocery-error" role="alert">{error}</p>}
            </div>

            <ul className="grocery-items">
                {items.map((item) => (
                    <li className="grocery-item" key={item.id}>
                        <label className="grocery-item-name">
                            <input
                                type="checkbox"
                                onChange={() => toggleItemChecked(item.id)}
                                checked={item.checked_off}
                            />
                            <span>{item.name} × {item.quantity}</span>
                        </label>
                        <div className="grocery-item-actions">
                            <button type="button" aria-label={`Increase quantity of ${item.name}`} onClick={() => updateListItemQuantity(item.id, "increment")}>+</button>
                            <button type="button" aria-label={`Decrease quantity of ${item.name}`} onClick={() => updateListItemQuantity(item.id, "decrement")}>−</button>
                            <button type="button" className="grocery-remove" aria-label={`Remove ${item.name}`} onClick={() => removeListItem(item.id)}>Del</button>
                        </div>
                        <label className="grocery-location">
                            Storage Location
                            <select
                                id={`storage-select-${item.id}`}
                                name="location"
                                value={String(
                                    item.storage_location?.location
                                    ?? item.storage_location
                                    ?? "refrigerator"
                                ).toLowerCase()}
                                onChange={(e) => handleLocationChange(e, item.id)}
                            >
                                <option value="refrigerator">Refrigerator</option>
                                <option value="pantry">Pantry</option>
                                <option value="freezer">Freezer</option>
                            </select>
                        </label>
                    </li>
                ))}
            </ul>
            <button
                type="button"
                className="grocery-primary"
                onClick={pushItemsToInventory}
                disabled={isTransferring}
            >
                {isTransferring ? "Transferring..." : "Complete List"}
            </button>
        </section>
    );
}