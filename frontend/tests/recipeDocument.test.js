import test from "node:test";
import assert from "node:assert/strict";
import { renderRecipeDocument } from "../src/lib/recipeDocument.js";

function createElement(tagName) {
    return {
        tagName,
        textContent: "",
        children: [],
        style: {},

        appendChild(child) {
            this.children.push(child);
        },

        set innerHTML(value) {
            assert.fail("Unsafe HTML insertion");
        }
    };
}

function createDocument() {
    return {
        title: "",
        createElement,

        body: {
            children: [],

            replaceChildren(...children) {
                this.children = children;
            }
        },

        write() {
            assert.fail("Unsafe document.write call");
        }
    };
}

test("recipe renderer preserves recipe content", () => {
    const document = createDocument();

    renderRecipeDocument(document, {
        name: "Pasta",
        ingredients: ["Pasta", "Salt"],
        measures: ["200 g", ""],
        instructions: "Boil water.\nCook pasta."
    });

    const [heading, list, instructions] =
        document.body.children;

    assert.equal(document.title, "Pasta");
    assert.equal(heading.tagName, "h1");
    assert.equal(heading.textContent, "Pasta");
    assert.equal(list.tagName, "ul");
    assert.equal(list.children.length, 2);
    assert.equal(list.children[0].textContent, "200 g Pasta");
    assert.equal(list.children[1].textContent, "Salt");

    assert.equal(
        instructions.textContent,
        "Boil water.\nCook pasta."
    );

    assert.equal(instructions.style.whiteSpace, "pre-wrap");
});

test("external HTML is assigned only as text", () => {
    const document = createDocument();
    const externalText = "<b>External content</b>";

    renderRecipeDocument(document, {
        name: externalText,
        ingredients: [externalText],
        measures: [externalText],
        instructions: externalText
    });

    const [heading, list, instructions] =
        document.body.children;

    assert.equal(document.title, externalText);
    assert.equal(heading.textContent, externalText);

    assert.equal(
        list.children[0].textContent,
        `${externalText} ${externalText}`
    );

    assert.equal(instructions.textContent, externalText);
});

test("missing optional recipe text is handled safely", () => {
    const document = createDocument();

    renderRecipeDocument(document, {
        name: null,
        ingredients: [],
        measures: [],
        instructions: null
    });

    assert.equal(document.title, "Recipe");
    assert.equal(document.body.children[1].children.length, 0);
    assert.equal(document.body.children[2].textContent, "");
});
