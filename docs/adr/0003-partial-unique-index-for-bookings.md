# ADR 0003: Partial Unique Index for Active Bookings

## Status

Accepted

## Context

`bookings.slot_id` had a unique constraint, so a slot could appear in only one booking row, ever. Cancelling a booking (`POST /api/v1/bookings/{booking_id}/cancel`) frees the slot, but the old row keeps its `slot_id`, so booking the slot again failed on the constraint.

The application already prevents double booking with an atomic update on `provider_slots.is_booked`. The database should still enforce the rule on its own, in case the flag and the bookings get out of sync.

## Decision

Replace the unique constraint with a partial unique index:

```sql
CREATE UNIQUE INDEX uq_bookings_active_slot_id ON bookings (slot_id) WHERE status <> 'cancelled';
```

- A slot can have any number of cancelled bookings and at most one booking in any other status.
- The index is declared on the `Booking` model (for `create_all` in tests) and in migration `f2a8c94d1e37` (for Postgres).
- PostgreSQL and SQLite both support partial indexes, so tests and production enforce the same rule.
- If the index rejects an insert, `create_booking` returns HTTP 409 "Slot is already booked".

## Alternatives considered

- **Drop the unique constraint and rely on `is_booked` only.** Simple, but nothing in the database stops two active bookings on one slot if the flag is wrong.
- **Delete the booking row on cancel.** Keeps the old constraint, but loses the booking history needed for the admin dashboard and support tickets.
- **Move cancelled bookings to a separate table.** Keeps history, but adds a table and a copy step for no gain over a partial index.

## Consequences

### Positive

- Slots can be rebooked after a cancellation.
- Double booking is still blocked at the database level.
- Booking history is kept.

### Trade-offs

- The index condition depends on the status value `cancelled`. A new status that should also free the slot needs a new migration.
- Downgrading past `f2a8c94d1e37` is refused while any slot has more than one booking row, because the old constraint cannot hold. Duplicate cancelled rows must be removed first.
