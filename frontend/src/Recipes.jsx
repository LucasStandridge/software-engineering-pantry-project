import { useEffect, useState } from "react";
import { supabase } from "./lib/supabase.js";
import { authenticatedFetch } from "./lib/authenticatedFetch.js";

const apiBase = "https://www.themealdb.com/api/json/v1/1";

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
        return <p>Please log in to access your grocery list.</p>;
    }

    return (
        <AuthenticatedRecipes
            key={session.access_token}
            token={session.access_token}
        />
    );
}

function AuthenticatedRecipes({token}) {
    const [currMeals, setCurrMealIngredients] = useState({});
    const [error, setError] = useState("");

    useEffect(() => {
        const controller = new AbortController();
        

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

        async function fetchMealData(path) {
            const response = await fetch(`${apiBase}/${path}`, {
                signal: controller.signal,
            });

            if (!response.ok) {
                throw new Error(`MealDB request failed (${response.status})`);
            }

            return response.json();
        }

        async function loadMeals(inventory) {
            try {
                const mealIds = new Set();

                for (const item of inventory) {
                    const data = await fetchMealData(
                        `filter.php?i=${encodeURIComponent(item)}`
                    );
                    console.log("MealDB filter result", {
                        ingredient: item,
                        matchCount: data.meals?.length ?? 0,
                    });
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

        // function normalizeIngredient(name) {
        //     return name.toLowerCase().replace(/[_\s]+/g, " ").trim();
        // }

        async function loadRecipesFromInventory() {
            setError("");

            try {
                const inventory = await updateInventory();
                if (controller.signal.aborted) return;

                console.log("Inventory used for recipe search", inventory);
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

    const openRecipePage = (event, meal) => {
        event.preventDefault();

        const newWindow = window.open("", "_blank");

        if (!newWindow) return;

        const ingredientsHtml = meal.ingredients
            .map((ingredient, index) => `
                <li>
                    ${
                        meal.measures[index]
                            ? `${meal.measures[index]} ${ingredient}`
                            : ingredient
                    }
                </li>
            `)
            .join("");

        newWindow.document.write(`
            <!DOCTYPE html>
            <html>
            <head>
                <title>${meal.name}</title>
            </head>
            <body>
                <h1>${meal.name}</h1>
                <ul>
                    ${ingredientsHtml}
                </ul>
                <p1>
                    ${meal.instructions}
                </p1>
            </body>
            </html>
        `);

        newWindow.document.close();
    };

    return (
        <>
            {error && <p>{error}</p>}

            <ol>
                {Object.entries(currMeals).map(([id, meal]) => (
                    <li key={id}>
                        <a
                            href="#"
                            onClick={(event) => openRecipePage(event, meal)}
                        >
                            {meal.name}
                        </a>
                    </li>
                ))}
            </ol>
        </>
    );
}