import { useEffect, useState } from "react";
import "./recipes.css";
import { supabase } from "./lib/supabase.js";
import { authenticatedFetch } from "./lib/authenticatedFetch.js";
import { renderRecipeDocument } from "./lib/recipeDocument.js";

//The api is used multiple times, so creating a const to hold the base url
//Limitations: API is case sensitive - i.e. the path for chicken THIGH is null, but chicken THIGHS contains information
//Further exploration of API and normalization rules may be necessary
const apiBase = "https://www.themealdb.com/api/json/v1/1";

//Get authentication and create session
export default function Recipes() {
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
        return <p>Please log in to access your recipes.</p>;
    }

    return (
        <AuthenticatedRecipes
            key={session.access_token}
            token={session.access_token}
        />
    );
}

//Once the session is authenticated, this function returns the actual page info
function AuthenticatedRecipes({token}) {
    const [currMeals, setCurrMealIngredients] = useState({});
    const [error, setError] = useState("");

    useEffect(() => {
        const controller = new AbortController();


        //Gets the food information from the users current inventory
        //Only saves names locally to use when referencing api
        async function updateInventory() {
            const response = await authenticatedFetch(token, "/api/inventory", {
                method: "GET",
                signal: controller.signal,
            });

            if (!response.ok) {
                const body = await response.json().catch(() => ({}));
                const message = body?.error?.message ?? body?.error;

                throw new Error(
                    typeof message === "string"
                        ? message
                        : `Could not load inventory (${response.status}).`
                );
            }

            const data = await response.json();
            return data.items.map((item) => item.name);
        }

        //Takes an id or name and returns the API information for the given id/name
        //IDs and names return different API information
        async function fetchMealData(path) {
            const response = await fetch(`${apiBase}/${path}`, {
                signal: controller.signal,
            });

            if (!response.ok) {
                throw new Error(`MealDB request failed (${response.status})`);
            }

            return response.json();
        }

        //Gets the API information for the items in inventory
        //Each inventory item is only saved once (two separate entries of chicken breast will not produce duplicate results)
        //Saves various information for use later, such as ingredients, measures for the ingredients, image, etc
        //Does not return anything, instead calls function setMealsById()
        //Includes commented code to exlude recipes in which the user has less than half of the necessary ingredients
        async function loadMeals(inventory) {
            try {
                const mealIds = new Set();

                for (const item of inventory) {
                    const data = await fetchMealData(
                        `filter.php?i=${encodeURIComponent(item)}`
                    );
                    for (const meal of data.meals ?? []) {
                        mealIds.add(meal.idMeal);
                    }
                }

                const mealsById = {};
                // const inventorySet = new Set(inventory.map(normalizeIngredient));

                for (const id of mealIds) {
                    const data = await fetchMealData(
                        `lookup.php?i=${encodeURIComponent(id)}`
                    );
                    const meal = data.meals?.[0];

                    if (!meal) continue;

                    const ingredients = [];
                    const measures = [];

                    for (let i = 1; i <= 20; i++) {
                        const ingredient = meal[`strIngredient${i}`]?.trim();

                        if (!ingredient) continue;

                        ingredients.push(ingredient);
                        measures.push(meal[`strMeasure${i}`]?.trim() ?? "");
                    }

                    //Requires that the user have at least half of the ingredients in order to show a recipe
                    //I thought it was a good idea but in practice I do not want us to have to test adding that many things to the pantry

                    // const required = new Set(ingredients.map(normalizeIngredient));
                    // let ownedCount = 0;

                    // for (const ingredient of required) {
                    //     if (inventorySet.has(ingredient)) {
                    //         ownedCount++;
                    //     }
                    // }

                    // if (required.size === 0 || ownedCount * 2 < required.size) {
                    //     console.log("Not enough owned ingredients, moving on")
                    //     continue;
                    // }else{
                    //     console.log("Enough ingredients, keeping")
                    // }

                    mealsById[id] = { name: meal.strMeal, ingredients, measures, instructions: meal.strInstructions };
                }

                if (!controller.signal.aborted) {
                    setCurrMealIngredients(mealsById);
                }

            } catch {
                if (!controller.signal.aborted) {
                    setError("Could not load recipes from TheMealDB.");
                }
            }
        }

        //Helper function for afformentioned exclusion of certain recipes
        // function normalizeIngredient(name) {
        //     return name.toLowerCase().replace(/[_\s]+/g, " ").trim();
        // }

        //Function that combines previous functions to update inventory and load the meal information
        async function loadRecipesFromInventory() {
            setError("");

            try {
                const inventory = await updateInventory();
                if (controller.signal.aborted) return;

                await loadMeals(inventory);
            } catch (err) {
                if (!controller.signal.aborted) {
                    console.error("Inventory request failed", err);
                    setError(err.message || "Could not load inventory.");
                }
            }
        }

        loadRecipesFromInventory();
        return () => controller.abort();
    }, [token]);

    //Creates links to new pages containing recipe information
    const openRecipePage = (event, meal) => {
        event.preventDefault();

        const newWindow = window.open("", "_blank");

        if (!newWindow) return;

        newWindow.opener = null;
        renderRecipeDocument(newWindow.document, meal);
    };

    return (
    <div className="recipes-page">
        <div className="recipes-hero">
            <div>
                <span className="recipes-eyebrow">PANTRY RECIPES</span>
                <h1>Find Your Next Meal</h1>
                <p>Discover recipes using ingredients you already have.</p>
            </div>
            <div className="recipes-hero-emoji">🍲</div>
        </div>

        {error && <p className="recipes-error">{error}</p>}

        <div className="recipes-heading">
            <div>
                <h2>Available Recipes</h2>
                <p>Recipes based on your current inventory.</p>
            </div>

            <span className="recipes-count">
                {Object.keys(currMeals).length} Recipes
            </span>
        </div>

        <div className="recipes-grid">
            {Object.entries(currMeals).map(([id, meal]) => (
                <div className="recipe-card" key={id}>
                    <div className="recipe-card-image">
                        <span className="recipe-card-emoji">🍽️</span>
                    </div>

                    <div className="recipe-card-content">
                        <span className="recipe-card-label">
                            PANTRY RECIPE
                        </span>

                        <h3>{meal.name}</h3>

                        <p>
                            {meal.ingredients.length} ingredients
                        </p>

                        <button
                            className="recipe-view-button"
                            onClick={(event) => openRecipePage(event, meal)}
                        >
                            View Recipe →
                        </button>
                    </div>
                </div>
            ))}
        </div>
    </div>
);
}
