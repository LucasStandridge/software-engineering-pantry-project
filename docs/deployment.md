# PantryPlanner Deployment and Database Operations

## Overview

PantryPlanner includes deployment configuration for a
single Render web service.

The production service runs Flask through Gunicorn and
serves both the compiled React application and REST API.

PostgreSQL persistence and authentication are provided
through Supabase.

## Deployment Files

| File | Responsibility |
| --- | --- |
| render.yaml | Render service configuration |
| scripts/render-build.sh | Dependency installation and frontend build |
| backend/config.py | Development and production configuration |
| backend/routes/frontend.py | Production frontend hosting |
| backend/.env.example | Backend configuration template |
| frontend/.env.example | Frontend configuration template |

## 1. Production Configuration

The deployment blueprint specifies the master branch,
Python runtime, build command, Gunicorn start command,
and application health endpoint.

The currently configured runtime versions are:

- Python 3.14.6
- Node.js 26.7.0

Runtime availability must be confirmed during the actual
Render deployment.

Automatic deployment is disabled in the blueprint to
allow coordinated releases.

## 2. Environment Variables

Configure these variables in the Render service environment.

| Variable | Purpose | Visibility |
| --- | --- | --- |
| APP_ENV | Set to production | Configuration |
| DATABASE_URL | PostgreSQL connection string | Secret |
| SUPABASE_URL | Supabase project URL | Public |
| SUPABASE_PUBLISHABLE_KEY | Authentication configuration | Public |
| USDA_API_KEY | FoodData Central API access | Secret |
| VITE_SUPABASE_URL | Frontend Supabase project URL | Public |
| VITE_SUPABASE_PUBLISHABLE_KEY | Frontend authentication configuration | Public |

The frontend and backend must use the same Supabase project.

Database credentials, USDA API keys, and privileged Supabase
credentials must never appear in frontend configuration,
repository files, or public deployment logs.

Production startup validates required backend configuration
and requires a PostgreSQL connection string.

Use an appropriately secured database connection with TLS.

## 3. Database Migration Safety

Database migrations are not automatically executed during
production application startup.

This is intentional: the shared database contains existing
records and historical schema differences.

Running every migration from the beginning against that
database may conflict with existing tables.

### Fresh local databases

For a new, isolated SQLite development database:

```bash
APP_ENV=development \
DATABASE_URL=sqlite:///pantry-local.db \
python -m flask --app backend.app:create_app db upgrade
```

This command is intended only for the specified local
development database.

### Existing shared databases

Before applying migrations to the shared Supabase database:

1. Obtain team authorization.
2. Coordinate a period without concurrent schema changes.
3. Confirm the deployment branch and migration revision.
4. Inspect existing tables, columns, constraints, and privileges.
5. Create a fresh private PostgreSQL backup.
6. Verify the backup archive and checksum.
7. Rehearse the migration against an isolated restored database.
8. Confirm preservation of existing records and relationships.
9. Verify that the migration connection has appropriate privileges.
10. Apply only the reviewed migration procedure.
11. Verify schema revisions, records, and access restrictions.

A migration baseline must not be stamped solely because
a similarly named table already exists.

Stamping an Alembic revision records migration history;
it does not modify or validate the corresponding schema.

Do not use destructive downgrade commands as an automatic
recovery mechanism for the existing shared database.

### Backup handling

PostgreSQL backups must be stored outside the repository
with restricted file permissions.

Database backups can contain private user data and must
not be attached to public GitHub issues or pull requests.

A backup restricted to the public schema does not constitute
a complete backup of Supabase authentication accounts,
provider configuration, or other managed project settings.

## 4. Render Deployment Procedure

After the required database migrations have been approved,
applied, and verified:

1. Connect the authorized GitHub repository to Render.
2. Configure the service using the repository blueprint.
3. Confirm runtime availability and build settings.
4. Supply the required environment variables.
5. Deploy the reviewed master revision.
6. Inspect build and startup logs.
7. Verify the public HTTPS application.

An initial deployment may occur when creating the service.
Do not create a production service against an unprepared
shared database.

The build command is:

```bash
bash scripts/render-build.sh
```

The configured production start command is:

```bash
gunicorn --bind 0.0.0.0:$PORT \
    --workers 1 \
    --threads 2 \
    --timeout 60 \
    'backend.app:create_app()'
```

## 5. Supabase Authentication Configuration

After obtaining the production HTTPS address, verify:

- The Google authentication provider is enabled.
- The production site URL is configured appropriately.
- Authorized redirect URLs match the frontend sign-in flow.
- Required local development redirect URLs remain available.

Coordinate authentication setting changes with the team.

A successful application build does not establish that
Google authentication is configured correctly.

## 6. Post-Deployment Verification

Use this checklist before considering a release complete.

### Application availability

- [ ] Public HTTPS address loads successfully.
- [ ] `/api/health` returns a successful response.
- [ ] Frontend assets load without errors.
- [ ] Direct navigation to supported frontend pages works.
- [ ] API requests are not incorrectly served as frontend HTML.

### Authentication and authorization

- [ ] Google sign-in completes successfully.
- [ ] Sign-out clears authenticated application state.
- [ ] Refreshing the application retains the expected session.
- [ ] Unauthenticated requests cannot access protected data.
- [ ] Separate users cannot access each other's records.

### Database and application functionality

- [ ] Required database migrations are present.
- [ ] Existing database records remain intact.
- [ ] Database privileges and row-level protections are verified.
- [ ] Grocery items persist across application reloads.
- [ ] Checked groceries transfer successfully to inventory.
- [ ] Repeating a completed transfer does not duplicate inventory.
- [ ] Inventory modifications persist correctly.
- [ ] Expiration summaries reflect stored inventory dates.
- [ ] Consumption and waste events update inventory.
- [ ] Sustainability statistics reflect lifecycle history.
- [ ] USDA food search succeeds.

### Release integrity

- [ ] Backend and frontend CI checks pass.
- [ ] Deployment logs contain no exposed credentials.
- [ ] Production configuration does not use SQLite.
- [ ] The deployed Git revision is recorded.
- [ ] The production URL is documented.

## 7. Troubleshooting

| Symptom | Checks |
| --- | --- |
| Authentication returns 503 | Verify backend Supabase configuration |
| Authentication returns 401 | Verify the session token and project configuration |
| Database connection fails | Verify connection settings, TLS, and privileges |
| Missing database table | Inspect migration history and schema readiness |
| Food search returns 503 | Verify USDA API configuration and service availability |
| Frontend fails to load | Inspect build output and frontend environment variables |
| OAuth redirect fails | Verify Supabase redirect configuration |

Do not print private credentials while troubleshooting.

## Deployment Status

The repository contains production hosting infrastructure
and automated deployment configuration tests.

The public deployment, shared database migration, and live
authentication checks must be confirmed separately.

A successful local build or passing regression suite does
not establish successful production deployment.
