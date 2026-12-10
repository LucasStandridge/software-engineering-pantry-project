# PantryPlanner Database Schema

## Overview

PantryPlanner uses a relational database to persist
user-specific inventory, grocery lists, and food lifecycle
history.

SQLAlchemy defines the application data models.
Flask-Migrate and Alembic manage schema revisions.

PostgreSQL is the shared and intended production database.
SQLite is supported for isolated local development and testing.

This document describes the application model schema.
The existing shared Supabase database has historical schema
differences that must be considered during migration.

## 1. Inventory Items

Table: `inventory_items`

Stores current pantry inventory.

| Column | Application model type | Constraints |
| --- | --- | --- |
| id | Integer | Primary key |
| item_name | String(100) | Required |
| user_id | UUID | Required |
| quantity | Numeric(10,2) | Required, positive |
| unit | String(20) | Required |
| category | String | Required |
| storage_location | String(50) | Required |
| expiration_date | Date | Nullable |
| created_at | DateTime | Required |
| updated_at | DateTime | Required |

The SQLAlchemy attributes `item_id` and `name` map to
the database columns `id` and `item_name`.

The API exposes `item_id` and `name` to frontend clients.

Separate inventory records can represent different batches
of the same food, including different expiration dates.

The application model defines a positive quantity constraint.
Existing shared database constraints may differ from the
model definition.

## 2. Grocery Items

Table: `grocery_items`

Stores persistent grocery lists associated with individual users.

| Column | Application model type | Constraints |
| --- | --- | --- |
| id | String(36) | UUID string, primary key |
| user_id | UUID | Required, indexed |
| name | String(100) | Required |
| normalized_name | Text | Required |
| data | JSON | Required |
| quantity | Integer | Required, positive |
| storage_location | JSON | Required |
| checked_off | Boolean | Required |
| created_at | DateTime | Required |

The model defines a unique constraint on:

```text
(user_id, normalized_name)
```

This prevents duplicate normalized grocery names within
one user's list while allowing different users to store
the same grocery product.

The JSON data field retains selected food information.

Storage locations support the existing grocery data format.
They are normalized when items are transferred to inventory.

## 3. Food Lifecycle Events

Table: `food_lifecycle_events`

Stores historical food consumption, waste, and corrections.

| Column | Application model type | Constraints |
| --- | --- | --- |
| id | Integer | Primary key |
| user_id | UUID | Required |
| inventory_item_id | Integer | Required, historical reference |
| name | String(100) | Required |
| event_type | String(20) | Required |
| quantity | Numeric(10,2) | Required, positive |
| unit | String(20) | Required |
| category | String | Required |
| storage_location | String(50) | Required |
| expiration_date | Date | Nullable |
| occurred_at | DateTime | Required |

Allowed event types:

- consumed
- wasted
- correction

The model defines database constraints for positive quantities
and supported event types.

A composite index on `user_id` and `occurred_at` supports
user-specific historical queries.

The historical inventory identifier intentionally does not
have a foreign key to the current inventory table.

This allows event records to survive removal of the original
inventory item.

Each event contains a snapshot of the relevant food information.

## 4. Logical Data Relationships

```mermaid
flowchart TD
    User[Supabase authenticated user]
    Grocery[grocery_items]
    Inventory[inventory_items]
    History[food_lifecycle_events]
    Analytics[Sustainability analytics]

    User -->|Owns| Grocery
    User -->|Owns| Inventory
    User -->|Owns| History
    Grocery -->|Checked item transfer| Inventory
    Inventory -->|Consumption, waste, correction| History
    Inventory --> Analytics
    History --> Analytics
```

The diagram represents application ownership and data flow,
not a complete set of physical foreign-key constraints.

The application uses the verified Supabase user UUID when
creating or retrieving user-specific records.

## 5. Transaction Management

### Grocery transfers

Checked grocery records are selected for the authenticated
user and transferred to inventory.

Inventory creation and grocery removal are committed together.
Failures roll back the transfer.

### Lifecycle operations

Consumption, waste, and correction events are recorded in
the same transaction as the corresponding inventory changes.

When inventory reaches zero, its record is removed while
the historical lifecycle event remains.

PostgreSQL row locking is used during these operations.
SQLite does not provide equivalent row-level locking behavior.

## 6. Sustainability Analytics

Sustainability statistics are calculated using inventory
and lifecycle history.

Corrections are excluded from consumption and waste metrics.

Consumption percentages are based on event counts rather
than total food mass.

Quantity totals must preserve their measurement units.
Different units cannot be interpreted as directly equivalent.

## 7. Migration History

| Revision | Responsibility |
| --- | --- |
| b8f2b0f64084 | Initial inventory table |
| 63f247e97416 | Inventory naming and ownership changes |
| 67a1b2c3d4e5 | Persistent grocery items |
| 68a1b2c3d4e5 | Food lifecycle events |
| 71a1b2c3d4e5 | Backend-managed table security |

Alembic records the applied revision in `alembic_version`.

Revision `71a1b2c3d4e5` enables PostgreSQL row-level security
and revokes direct access from PUBLIC, anon, and authenticated
roles on grocery_items, food_lifecycle_events, and alembic_version.

It also revokes access to the lifecycle event ID sequence.
These protections do not apply to SQLite.

The migration is merged into master. Its application to the
shared database requires separate verification.

## 8. Shared Database Considerations

The shared Supabase database predates parts of the current
Alembic migration history.

Existing inventory records, authentication relationships,
and legacy grocery tables must be preserved.

The existing schema is not identical to a database created
from the complete migration chain.

Before modifying the shared database:

1. Coordinate the operation with the development team.
2. Inspect the existing schema and migration history.
3. Create and verify a private database backup.
4. Rehearse the migration in an isolated database.
5. Confirm that existing records and constraints are preserved.
6. Verify database permissions after migration.

Do not recreate existing tables or assume that an existing
database can safely run every migration from the beginning.

## 9. Current Limitations

- Application ownership checks are not a substitute for
  database-level access restrictions.
- Existing shared database column types and constraints
  differ from some application model definitions.
- Ordinary inventory PATCH operations do not generate
  lifecycle events.
- Legacy grocery tables remain separate from the current
  persistent grocery model.
- Household sharing and standardized product relationships
  are not represented by the current application models.

## Related Documentation

- [Backend API reference](api-reference.md)
- [Inventory API](inventory-api.md)
- [Developer setup](../../README.md)
