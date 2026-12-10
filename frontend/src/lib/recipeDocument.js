/**
 * Render external recipe content as text, never executable HTML.
 */
export function renderRecipeDocument(document, meal) {
    document.title = String(meal.name ?? "Recipe");

    const heading = document.createElement("h1");
    heading.textContent = String(meal.name ?? "Recipe");

    const list = document.createElement("ul");

    meal.ingredients.forEach((ingredient, index) => {
        const item = document.createElement("li");
        const measure = meal.measures[index];

        item.textContent = measure
            ? `${measure} ${ingredient}`
            : String(ingredient);

        list.appendChild(item);
    });

    const instructions = document.createElement("p");
    instructions.textContent = String(meal.instructions ?? "");
    instructions.style.whiteSpace = "pre-wrap";

    document.body.replaceChildren(
        heading,
        list,
        instructions
    );
}
