# PantryPlanner Backend API Reference

The Flask REST API provides authenticated grocery management,
inventory management, expiration tracking, food lifecycle
history, sustainability analytics, and USDA food search.

## 1. API Overview

Base path: `/api`

API responses use JSON except successful operations that
return HTTP 204 No Content.

| Feature | Data source |
| --- | --- |
| Grocery lists | User-owned database records |
| Inventory | User-owned database records |
| Expiration tracking | Calculated from inventory |
| Food lifecycle history | Persistent event records |
| Sustainability | Calculated from inventory and lifecycle events |
| Food search | USDA FoodData Central |
| Authentication | Supabase Auth |

## 2. Authentication

Protected endpoints require a Supabase access token:

```http
Authorization: Bearer YOUR_ACCESS_TOKEN
Content-Type: application/json
```

The backend validates the token through Supabase Auth and
uses the verified user UUID to identify the owner of records.

Clients must not provide an arbitrary user ID to determine
record ownership.

| Status | Meaning |
| --- | --- |
| 401 | Missing, invalid, or expired access token |
| 503 | Backend authentication configuration unavailable |

Access to another user's inventory or grocery records is
treated as an unavailable record rather than exposing its owner.

## 3. Grocery List API

Grocery records are persistent and scoped to the authenticated
user. Each item has a string UUID.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /api/items | Retrieve grocery list |
| POST | /api/items | Add an item |
| POST | /api/items/{id}/increment | Increase quantity |
| POST | /api/items/{id}/decrement | Decrease quantity |
| POST | /api/items/{id}/toggle-checked | Toggle checked status |
| PATCH | /api/items/{id}/storage-location | Set storage location |
| DELETE | /api/items/{id}/delete | Remove grocery item |
| POST | /api/items/complete | Transfer checked items to inventory |

### Creating grocery items

Example request:

```json
{
  "name": "Whole Milk",
  "data": {
    "fdc_id": 123456,
    "description": "Whole Milk",
    "brand": "Example Brand"
  }
}
```

Matching normalized names are combined within the same user's
grocery list. Duplicate additions increase the quantity instead
of creating another grocery record.

New grocery items default to a quantity of one and an unchecked
status.

Example grocery record:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "name": "Whole Milk",
  "quantity": 1,
  "checked_off": false,
  "storage_location": "Refrigerator",
  "data": {
    "fdc_id": 123456,
    "description": "Whole Milk",
    "brand": "Example Brand"
  }
}
```

Decrementing an item with quantity one removes that item.

### Completing grocery lists

`POST /api/items/complete` transfers checked grocery items
into the authenticated user's inventory.

The operation:

1. Selects checked grocery records owned by the user.
2. Validates their inventory fields and storage locations.
3. Creates corresponding inventory records.
4. Removes the transferred grocery records.
5. Commits the complete operation as one database transaction.

Unchecked grocery items remain in the grocery list.

If any transfer fails, the transaction is rolled back.
Successfully transferred records cannot be transferred again
unless they are added to the grocery list again.

Storage locations are normalized during transfer:

| Grocery location | Inventory location |
| --- | --- |
| Refrigerator or Fridge | Fridge |
| Freezer | Freezer |
| Pantry or Dry Pantry | Dry Pantry |

Transferred quantities use the unit `each`. Category information
is taken from available food data or defaults to `Other`.

Expiration dates are not automatically inferred.

## 4. Inventory API

Inventory endpoints require authentication and operate only
on records belonging to the verified user.

Inventory identifiers are integers, unlike grocery UUIDs.

| Method | Endpoint | Success |
| --- | --- | --- |
| GET | /api/inventory | 200 |
| GET | /api/inventory/{item_id} | 200 |
| POST | /api/inventory | 201 |
| PATCH | /api/inventory/{item_id} | 200 |
| DELETE | /api/inventory/{item_id} | 204 |

### Create inventory

Example request:

```json
{
  "name": "Milk",
  "quantity": 2,
  "unit": "liters",
  "storage_location": "Fridge",
  "category": "Dairy",
  "expiration_date": "2026-12-15"
}
```

| Field | Required | Validation |
| --- | --- | --- |
| name | Yes | Nonblank string, maximum 100 characters |
| quantity | Yes | Positive, finite, below 100 million, at most two decimal places |
| unit | Yes | Nonblank string, maximum 20 characters |
| storage_location | Yes | Nonblank string, maximum 50 characters |
| category | Yes | Nonblank string, maximum 100 characters |
| expiration_date | No | Valid YYYY-MM-DD date or null |

Boolean quantities are rejected.

Unknown fields and empty update objects are rejected.
PATCH requests update only the supplied fields.

### Response format

Single-record retrieval, creation, and update return:

```json
{
  "item": {
    "item_id": 1,
    "name": "Milk",
    "quantity": 2.0,
    "unit": "liters",
    "category": "Dairy",
    "storage_location": "Fridge",
    "expiration_date": "2026-12-15",
    "created_at": "2026-12-09T12:00:00",
    "updated_at": "2026-12-09T12:00:00"
  }
}
```

The collection endpoint returns an `items` array.

An unknown or inaccessible inventory item returns 404.

Deleting an inventory item records a lifecycle correction
for its remaining quantity before removing the record.
Corrections are not classified as consumption or waste.

## 5. Expiration Tracking

```http
GET /api/inventory/expiration-summary
```

Returns the authenticated user's inventory records and
expiration status counts.

| Status | Classification |
| --- | --- |
| expired | Expiration date before today |
| expiring_soon | Today through three days from today |
| fresh | More than three days away |
| unknown | No expiration date |

Statuses are calculated using the backend's current date.

The response includes `total`, `counts`, and `items`.
Each inventory record includes an additional
`expiration_status` field.

The endpoint classifies inventory but does not send notifications.

## 6. Food Lifecycle API

```http
POST /api/inventory/{item_id}/lifecycle
```

Example request:

```json
{
  "event_type": "consumed",
  "quantity": 1
}
```

Exactly two fields are required: `event_type` and `quantity`.

Supported event types:

| Event | Meaning |
| --- | --- |
| consumed | Food was used or eaten |
| wasted | Food was discarded |
| correction | Inventory was adjusted without classifying food use |

Quantities must be positive, finite, below 100 million,
and have at most two decimal places.

The removed quantity cannot exceed available inventory.

The operation creates a historical event and reduces the
inventory quantity in one transaction. If no quantity remains,
the inventory record is deleted.

Successful requests return HTTP 201 with:

- `event`: The recorded lifecycle event.
- `remaining_quantity`: Quantity remaining in inventory.
- `item_removed`: Whether the inventory record was deleted.

### Lifecycle history

```http
GET /api/inventory/lifecycle?limit=25&offset=0
```

| Parameter | Default | Validation |
| --- | --- | --- |
| limit | 100 | Integer from 1 through 100 |
| offset | 0 | Nonnegative integer |

The response contains `events`, `limit`, `offset`, and
`has_more`.

Events are sorted newest first and contain the inventory
identifier, food name, event type, quantity, unit, category,
storage location, expiration date, and event timestamp.

Historical events retain these values even if the original
inventory record no longer exists.

Ordinary inventory PATCH operations do not automatically
generate lifecycle events. Use the lifecycle endpoint when
recording consumption or waste.

## 7. Sustainability API

```http
GET /api/sustainability/summary
```

Returns personalized sustainability statistics and achievements
derived from the authenticated user's inventory and lifecycle
history.

The response is marked `Cache-Control: private, no-store`.

Corrections are excluded from consumption and waste metrics.
Consumption percentages represent recorded event counts,
not a percentage of total food mass.

Quantities associated with different measurement units must
not be interpreted as a single combined physical quantity.

## 8. USDA Food Search

```http
GET /api/foods/search?q=milk
```

Searches USDA FoodData Central using a nonblank query.

Results can provide food identifiers, descriptions, and
brand information for grocery-list integration.

The backend requires a configured `USDA_API_KEY`.
This credential must not be exposed to the frontend.

External service failures or missing configuration may
produce HTTP 503 responses.

## 9. Health Endpoint

```http
GET /api/health
```

Used to check whether the Flask application is responding.

A successful response does not independently establish that
the database, authentication provider, or USDA API is available.

## 10. Error Handling

The API uses HTTP status codes and JSON error bodies.

Depending on the endpoint, errors can use a string:

```json
{
  "error": "Authentication required"
}
```

Or a structured object:

```json
{
  "error": {
    "code": "bad_request",
    "message": "Missing required field: quantity"
  }
}
```

| Status | Meaning |
| --- | --- |
| 400 | Invalid request |
| 401 | Authentication required or invalid |
| 404 | Requested record unavailable |
| 405 | Unsupported HTTP method |
| 500 | Unexpected server error |
| 503 | Required service or configuration unavailable |

Frontend clients should handle both error formats and must
not attempt to parse HTTP 204 responses as JSON.

## Related Documentation

- [Inventory API guide](inventory-api.md)
- [Database schema](inventory-schema.md)
- [Developer setup](../../README.md)
