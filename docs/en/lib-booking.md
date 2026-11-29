# Library Booking (IC Rooms)

IC library research room, meeting room, training room, recording studio, 3D printing booking.

**Auth:** `LibBookingClient` — auth-agnostic, pass an authenticated session.

---

## CLI

```bash
sustech lib-booking whoami          # show current user info
sustech lib-booking home-summary    # idle room summary (homepage)
sustech lib-booking policy          # print the library booking policy
```

---

## Python API

```python
from sustech_survival.lib.booking import lib_booking

c = lib_booking()
me = c.whoami()
summary = c.home_summary()
labs = c.labs()
rooms = c.rooms(class_kind=1, date="2026-07-13")
count = c.reservation_count()
my = c.my_reservations()
# c.add_reservation(lab_id=..., date=..., period=...)  # destructive — dry_run first

## Advance window and future availability

The discussion-room advance limit is two campus calendar days, rather than a rolling 48-hour
interval: a later hour two dates ahead is allowed by the local check. Aware clocks are converted to
UTC+8 before policy comparison; naive booking times already mean campus time. Duration, co-applicant
and cancellation checks still apply. The server remains authoritative for whether a request succeeds.

`room_schedule(dev_id, day, lab_id=...)` reads that date's official reservation calendar.
`interval_availability(..., begin=..., end=...)` checks the complete requested interval against
opening windows and reservations; incomplete calendar coverage is unknown, never free. Live
homepage occupancy is not used as a forecast. Research-room calendars use the separate official
`reserve/researchRoom` endpoint. Library booking does not assume campus Wi-Fi is required.
