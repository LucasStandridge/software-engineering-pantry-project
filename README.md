# PantryPlanner

PantryPlanner is a full-stack household food management
application designed to help users organize their groceries,
manage pantry inventory, track expiration dates, and reduce
food waste.

Developed as a collaborative software engineering project,
the application combines persistent data management,
authenticated user accounts, external food information,
and personalized sustainability analytics.

## Features

- Google authentication through Supabase.
- User-specific pantry inventory and grocery lists.
- USDA FoodData Central food search.
- Persistent grocery list management.
- Transfer of checked grocery items into pantry inventory.
- Inventory quantity, storage location, and expiration tracking.
- Dashboard with inventory and expiration summaries.
- Food consumption, waste, and inventory correction tracking.
- Personalized sustainability analytics and achievements.
- Inventory-based recipe discovery through TheMealDB.
- Nutrition tracking through the USDA Food Database API

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | React, JavaScript, Vite |
| Navigation | React Router |
| Backend | Python, Flask |
| Database | PostgreSQL (Supabase), SQLite (local development) |
| ORM | SQLAlchemy |
| Database migrations | Flask-Migrate, Alembic |
| Authentication | Supabase Auth, Google OAuth |
| External food data | USDA FoodData Central API, TheMealDB |
| Production server | Gunicorn |
| Deployment | Render |
| Backend testing | pytest |
| Frontend testing | Node.js test runner |
| Continuous integration | GitHub Actions |
| Frontend linting | Oxlint |

## Application Architecture

During local development, Vite serves the React application
and proxies API requests to Flask. In production, Gunicorn
runs Flask, which serves both the compiled React application
and the backend API.

```mermaid
flowchart TD
    User[User Browser] --> React[React Frontend]
    React --> Auth[Supabase Authentication]
    React --> Flask[Flask REST API]
    Flask --> Auth
    Flask --> Database[(PostgreSQL Database)]
    Flask --> USDA[USDA FoodData Central]
```

Supabase authenticates users. Flask verifies access tokens
and enforces record ownership before performing authenticated
database operations.

## Project Structure

```text
PantryPlanner/
├── backend/
│   ├── app.py
│   ├── auth.py
│   ├── config.py
│   ├── extensions.py
│   ├── models/
│   ├── routes/
│   ├── services/
│   ├── tests/
│   ├── docs/
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   ├── package.json
│   ├── vite.config.js
│   └── .env.example
├── migrations/
├── scripts/
├── .github/workflows/
├── render.yaml
├── CONTRIBUTING.md
└── README.md
```

## Local Development

### 1. Prerequisites

Install Python, Node.js, npm, and Git.

The production configuration currently targets Python 3.14.6
and Node.js 26.7.0. These versions have also been used for
local development and testing.

A Supabase project and USDA FoodData Central API key are
required for the corresponding authenticated and food search
functionality.

### 2. Clone the repository

```bash
git clone https://github.com/LucasStandridge/software-engineering-pantry-project.git
cd software-engineering-pantry-project
```

### 3. Install backend dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate

python -m pip install -r backend/requirements.txt
python -m pip install pytest==9.2.0
```

On Windows PowerShell, activate the virtual environment with:

```powershell
.venv\Scripts\Activate.ps1
```

### 4. Install frontend dependencies

```bash
npm --prefix frontend ci --include=dev
```

### 5. Configure environment variables

Copy the provided templates if the destination files do not
already exist:

```bash
cp -n backend/.env.example backend/.env
cp -n frontend/.env.example frontend/.env.local
```

Fill in the required configuration values using your own
credentials or the approved team development configuration.

#### Backend configuration

File: `backend/.env`

| Variable | Purpose |
| --- | --- |
| APP_ENV | development or production |
| DATABASE_URL | PostgreSQL connection string |
| SUPABASE_URL | Supabase project URL |
| SUPABASE_PUBLISHABLE_KEY | Supabase public authentication key |
| USDA_API_KEY | USDA FoodData Central API key |

The backend supports configuration from the following
sources, in order of precedence:

1. Existing runtime environment variables.
2. Project root `.env`.
3. `backend/.env`.
4. `backend/.env.local`.

Earlier sources take precedence over later sources.

Supabase configuration is available from the project's
dashboard. A USDA API key can be requested through the
[FoodData Central API key registration page](https://fdc.nal.usda.gov/api-key-signup/).

#### Frontend configuration

File: `frontend/.env.local`

```dotenv
VITE_SUPABASE_URL=your_supabase_project_url
VITE_SUPABASE_PUBLISHABLE_KEY=your_publishable_key
```

The frontend and backend must reference the same Supabase
project for authentication to function correctly.

Never include database passwords, USDA API keys, or Supabase
service-role credentials in frontend environment variables.

Variables prefixed with `VITE_` are included in the browser
application and must be treated as public.

### 6. Initialize a fresh local database

For isolated development using SQLite, explicitly select
a new local database:

```bash
APP_ENV=development \
DATABASE_URL=sqlite:///pantry-local.db \
python -m flask --app backend.app:create_app db upgrade
```

Use the same database URL when starting the backend.

Do not run migration commands against the shared Supabase
database without coordinating with the team. The existing
shared schema requires a separately verified migration
baseline and backup procedure.

### 7. Start the application

Start the backend from the repository root:

```bash
APP_ENV=development \
DATABASE_URL=sqlite:///pantry-local.db \
python -m flask --app backend.app:create_app run --debug
```

In a second terminal, start the frontend:

```bash
npm --prefix frontend run dev
```

Development addresses:

- Frontend: http://localhost:5173
- Backend: http://127.0.0.1:5000
- Backend health check: http://127.0.0.1:5000/api/health

For approved Supabase-connected development, omit the
explicit SQLite URL override when starting Flask.

Google sign-in requires the corresponding Supabase provider
configuration and authorized redirect URLs.

## Testing

Run all tests from the repository root.

### Backend regression suite

```bash
APP_ENV=development \
DATABASE_URL=sqlite:///:memory: \
python -m pytest backend/tests -q
```

The backend tests use isolated databases and mocked
authentication. They should not modify the shared
Supabase database.

### Frontend regression tests

```bash
npm --prefix frontend test
```

### Frontend linting

```bash
npm --prefix frontend run lint
```

### Production frontend build

```bash
npm --prefix frontend run build
```

### Dependency integrity

```bash
python -m pip check
```

GitHub Actions provides automated backend and frontend
validation for pull requests.

## API Documentation

The backend provides REST endpoints for:

| API | Responsibility |
| --- | --- |
| /api/health | Application availability |
| /api/items | Authenticated grocery list management |
| /api/items/complete | Grocery-to-inventory transfer |
| /api/inventory | Authenticated pantry management |
| /api/inventory/expiration-summary | Expiration classification |
| /api/inventory/lifecycle | Food lifecycle history |
| /api/sustainability/summary | Personalized sustainability metrics |
| /api/foods/search | USDA food search |

Authenticated endpoints require a valid Supabase bearer
access token.

See the [Backend API Reference](backend/docs/api-reference.md)
for detailed endpoint contracts and validation requirements.

## Database Management

Database schema changes are versioned through Alembic.

The principal application tables are:

- `inventory_items`: Current pantry inventory.
- `grocery_items`: Persistent user-specific grocery lists.
- `food_lifecycle_events`: Consumption, waste, and correction history.
- `alembic_version`: Applied migration revision.

The shared Supabase database also contains earlier grocery
list tables that are retained for compatibility.

Inventory and grocery transfers use database transactions.
Lifecycle events preserve historical information even when
the associated inventory item has been removed.

## Production Deployment

See the [Deployment and Database Operations Guide](docs/deployment.md)
for deployment configuration, migration safeguards, and release
verification procedures.

The repository includes a Render deployment blueprint
(`render.yaml`) and production build script
(`scripts/render-build.sh`).

The deployment process installs backend dependencies,
builds the React frontend, and starts Flask using Gunicorn.

Production requires PostgreSQL and configured Supabase and
USDA environment variables. Automatic deployment is disabled
in the blueprint to allow coordinated releases.

Production migrations must be reviewed and applied separately
before launching features that depend on the new schema.

A public deployment URL will be documented after successful
deployment and live application verification.

## Security

The application includes:

- Supabase access-token validation.
- User-specific database queries.
- Cross-user access restrictions.
- Server-side input validation.
- Transactional grocery transfers and lifecycle updates.
- Production configuration validation.
- Environment-based secret management.
- Restricted production frontend file serving.
- Safe text rendering of external recipe content.
- PostgreSQL security migration for backend-managed tables.

Real credentials must never be committed to GitHub.
Use the provided `.env.example` files only for documenting
configuration requirements.

Database backups must be stored privately outside the
repository.

## Current Limitations

- Google authentication requires correctly configured
  Supabase provider and redirect settings.
- Sustainability consumption percentages are based on
  recorded event counts, not total food mass.
- Quantities with different measurement units are not
  combined into a single physical quantity.
- Expiration tracking depends on dates supplied by users.
- Production deployment and live application verification
  must be completed separately from local regression testing.
- Some frontend lint warnings and migration deprecation
  warnings remain.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for our development
workflow, branching conventions, pull request process,
and team collaboration guidelines.

GitHub Issues and the project board are used to coordinate
development and track feature completion.
