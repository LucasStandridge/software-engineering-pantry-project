# PantryPlanner Inventory API

## Overview

The inventory API provides authenticated, persistent pantry
management through Flask and SQLAlchemy.

Users can create inventory records, update quantities and
storage locations, track expiration dates, and record food
consumption and waste.

All inventory operations are scoped to the authenticated user.

## Authentication

Protected requests require a valid Supabase access token.

```http
Authorization: Bearer YOUR_ACCESS_TOKEN
Content-Type: application/json
```

The backend determines record ownership from the verified
authentication token rather than a user-supplied identifier.

## Endpoints

| Method | Endpoint | Responsibility |
| --- | --- | --- |
| GET | /api/inventory | List user inventory |
| GET | /api/inventory/{item_id} | Retrieve one record |
| POST | /api/inventory | Create inventory |
| PATCH | /api/inventory/{item_id} | Update inventory |
| DELETE | /api/inventory/{item_id} | Remove inventory as a correction |
| GET | /api/inventory/expiration-summary | Retrieve expiration statuses |
| POST | /api/inventory/{item_id}/lifecycle | Record food usage or removal |
| GET | /api/inventory/lifecycle | Retrieve lifecycle history |

## Creating Inventory

Example request to `POST /api/inventory`:

```json
{
  "name": "Milk",
  "quantity": 2,
  "unit": "liters",
  "category": "Dairy",
  "storage_location": "Fridge",
  "expiration_date": "2026-12-15"
}
```

Successful creation returns HTTP 201 and the created record.

Inventory items contain an integer identifier, quantity,
measurement unit, category, storage location, optional
expiration date, and creation and modification timestamps.

The `expiration_date` field is optional. All other writable
fields shown in the example are required on creation.

## Updating Inventory

Example request to `PATCH /api/inventory/1`:

```json
{
  "storage_location": "Freezer",
  "quantity": 1.5
}
```

Only supplied fields are modified.

To clear an expiration date:

```json
{
  "expiration_date": null
}
```

Ordinary PATCH operations do not create lifecycle events.
Use the lifecycle endpoint to record consumption or waste.

## Food Lifecycle Management

Lifecycle operations distinguish actual food use from
inventory corrections.

| Event | Meaning |
| --- | --- |
| consumed | Food was used or eaten |
| wasted | Food was discarded |
| correction | Inventory was adjusted |

Example request to `POST /api/inventory/1/lifecycle`:

```json
{
  "event_type": "consumed",
  "quantity": 0.5
}
```

The backend records a historical event and subtracts the
specified quantity from inventory in one transaction.

If the remaining quantity reaches zero, the inventory
record is removed while the historical event is preserved.

The requested quantity cannot exceed available inventory.

Deleting an inventory record through the DELETE endpoint
records a correction for its entire remaining quantity.

Corrections do not contribute to consumption or waste totals.

## Expiration Tracking

The expiration summary classifies records relative to the
backend's current date.

| Status | Condition |
| --- | --- |
| expired | Before today |
| expiring_soon | Today through three days from today |
| fresh | More than three days away |
| unknown | No expiration date |

Expiration status is calculated dynamically rather than
stored in the database.

## Grocery List Integration

Checked grocery items can be transferred to inventory through
`POST /api/items/complete`.

The transfer creates inventory records and removes the
corresponding grocery items in one transaction.

A failed transfer rolls back the operation.

Transferred items use the unit `each`, normalized storage
locations, and available category information.

## Validation and Error Handling

Inventory validation includes:

- Required nonblank text fields.
- Positive, finite quantities with at most two decimal places.
- Quantity values below 100,000,000.
- Valid expiration dates or null.
- Rejection of unsupported fields and empty PATCH requests.
- Authentication and ownership checks.

An inaccessible or nonexistent inventory record returns 404.

See the [Backend API Reference](api-reference.md) for complete
field limits, response structures, authentication requirements,
and error handling.

## Testing

From the repository root:

```bash
APP_ENV=development \
DATABASE_URL=sqlite:///:memory: \
python -m pytest backend/tests -q
```

Automated tests cover inventory operations, authentication,
ownership isolation, validation, expiration classification,
lifecycle transactions, and grocery transfers.

## Related Documentation

- [Backend API reference](api-reference.md)
- [Database schema](inventory-schema.md)
- [Developer setup](../../README.md)
