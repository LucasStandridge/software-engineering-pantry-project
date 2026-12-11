import { useEffect, useState } from "react";
import "./recipes.css";

const inventory = ["chicken_breast"]; // Replace with actual inventory from server when working
const apiBase = "https://www.themealdb.com/api/json/v1/1";

export default function Recipes() {
    const [currMeals, setCurrMealIngredients] = useState({});
    const [error, setError] = useState("");

    useEffect(() => {
        const controller = new AbortController();

        async function fetchMealData(path) {
            const response = await fetch(`${apiBase}/${path}`, {
                signal: controller.signal,
            });

            if (!response.ok) {
                throw new Error(`MealDB request failed (${response.status})`);
            }

            return response.json();
        }

        async function loadMeals() {
            setError("");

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

        loadMeals();
        return () => controller.abort();
    }, []);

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

    const trimRecipePage = () => {
        return
    }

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