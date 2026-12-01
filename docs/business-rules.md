# Business Rules

These rules define the expected business behaviour of Vaani AI. Rules that are decided but not yet implemented are marked as "not implemented yet".

These rules may only be changed through a PR reviewed by the mentor.

## Supported Cities

- The supported cities are Hyderabad, Vijayawada, Guntur, Visakhapatnam, and Tirupati.

## Supported Services

- The supported services are plumber, electrician, water_tanker, ac_repair, carpenter, house_cleaning, pest_control, appliance_repair, ro_service, and painter.

## Pricing Rules

- The current price estimate does not apply an urgency-based price adjustment.
- The base plumber price range is ₹200–₹600.
- The base electrician price range is ₹200–₹600.
- The base water tanker price range is ₹500–₹1,200.
- The base AC repair price range is ₹400–₹1,500.
- The base carpenter price range is ₹300–₹900.
- The base house cleaning price range is ₹1,500–₹4,000.
- The base pest control price range is ₹800–₹2,500.
- The base appliance repair price range is ₹300–₹1,200.
- The base RO service price range is ₹300–₹800.
- The base painter price range is ₹2,000–₹8,000.
- Hyderabad prices are calculated using a 1.2 multiplier.
- Visakhapatnam prices are calculated using a 1.1 multiplier.
- All other cities use a 1.0 multiplier.
- The price estimate returns no result for an unsupported service.
- Current prices are sample estimates for a basic visit.

## Time Windows

All times are in IST.

| Word | Window |
|---|---|
| Morning | 08:00 to 12:00 |
| Afternoon | 12:00 to 16:00 |
| Evening | 16:00 to 20:00 |
| Urgent / Now / Jaldi / Ventane | Within 2 hours |

## Urgency Levels

| Level | Meaning |
|---|---|
| Emergency | Safety risk involving gas, sparks, electric shock, or flooding. |
| Today | The user wants the service today. |
| Flexible | The user can accept a booking within the next few days. |

- Emergency requests must show safety instructions before booking.

## Slot Rules

- Each booking slot has a start time and an end time.
- The documented slot length is 2 hours.
- Bookings are allowed between 08:00 and 20:00.
- Bookings can be requested for today and the next 7 days.
- Each provider slot has a booked or available status.
- A booking record can reference only one unique provider slot.
- Each provider slot can have at most one booking.

## Provider Rules

- Provider search returns active providers matching the requested service and city.
- Provider search orders matching providers by rating from highest to lowest.
- Provider search returns a maximum of 5 providers by default.
- The current project has no provider app.
- The matched provider automatically accepts every booking (not implemented yet).
- Provider availability filtering is not implemented yet.

## Booking States

Allowed status transitions (not implemented yet):

```text
pending -> confirmed -> completed
pending -> cancelled
confirmed -> rescheduled -> confirmed
confirmed -> cancelled
any -> failed (system error)
```

## Cancellation and Rescheduling

- The existing business rule allows free cancellation or rescheduling up to 1 hour before the slot (not implemented yet).
- The current backend does not implement cancellation or rescheduling limits.

## Clarifying Questions

- The assistant asks one question at a time.
- After 3 unanswered or unclear answers, the assistant creates a manual ticket for the admin.

## Open Questions

1. Should emergency requests have an additional price multiplier?
2. Should same-day or urgent requests have an additional service charge?
3. Should provider working hours be fixed or configurable for each provider?
4. How many times can a customer reschedule a booking?
5. Should cancellation within 1 hour of the slot incur a cancellation fee?
6. What should happen when no active provider is available for the requested service and city?
7. Should the system offer the next available slot when the requested slot is unavailable?
