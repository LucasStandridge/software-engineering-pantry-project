# PantryPlanner Frontend

The PantryPlanner frontend is a React application built with
Vite and JavaScript.

It communicates with the Flask REST API and uses Supabase
for user authentication.

## Development Setup

From the repository root, install frontend dependencies:

```bash
npm --prefix frontend ci --include=dev
```

Create the local environment configuration if it does not
already exist:

```bash
cp -n frontend/.env.example frontend/.env.local
```

Configure the Supabase project:

```dotenv
VITE_SUPABASE_URL=your_supabase_project_url
VITE_SUPABASE_PUBLISHABLE_KEY=your_publishable_key
```

These values must reference the same Supabase project as
the backend authentication configuration.

Do not include private credentials in VITE-prefixed variables.

## Running the Frontend

Start the Flask backend using the instructions in the
[main README](../README.md).

Then start Vite:

```bash
npm --prefix frontend run dev
```

The default frontend address is:

http://localhost:5173

Vite proxies requests beginning with `/api` to:

http://127.0.0.1:5000

The backend must be running for API-dependent features
to function.

## Authentication

Supabase manages user authentication and Google sign-in.

Authenticated API requests must include the user's current
Supabase access token.

Google authentication requires appropriate provider
configuration and authorized redirect URLs in Supabase.

User-specific application state must not be reused across
different authenticated accounts.

## Application Features

The frontend provides interfaces for:

- Dashboard and expiration summaries.
- Pantry inventory management.
- Grocery list management.
- Food search.
- Inventory-based recipe discovery.
- Consumption and waste tracking.
- Sustainability statistics.
- User authentication.

## Recipe Integration

The recipe page retrieves authenticated pantry inventory
and uses food names to search TheMealDB.

Inventory item names are sent to this external service
as ingredient search terms. Authentication tokens are
not included in these recipe requests.

Recipes are deduplicated by their external meal identifiers.
Recipe details are displayed using safe DOM text rendering.

Results may require ingredients that the user does not own.
Ingredient matching depends on TheMealDB's supported names.

## Development Commands

Run these commands from the repository root:

| Command | Purpose |
| --- | --- |
| npm --prefix frontend run dev | Start development server |
| npm --prefix frontend test | Run frontend tests |
| npm --prefix frontend run lint | Run Oxlint |
| npm --prefix frontend run build | Create production build |
| npm --prefix frontend run preview | Preview compiled frontend |

The preview command alone does not provide the Flask API.

## Production Build

The production build is generated in `frontend/dist`.

The deployed Flask application serves these compiled files
alongside the backend API.

Frontend environment variables must be available during
the build process because Vite embeds them into the
compiled application.

## Related Documentation

- [Project setup](../README.md)
- [Backend API reference](../backend/docs/api-reference.md)
- [Deployment guide](../docs/deployment.md)
- [Contribution guidelines](../CONTRIBUTING.md)
