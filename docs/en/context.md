# Context

"What's happening right now" — a daily-use snapshot for AI agents and students.

Returns: date, current semester week, next deadlines, upcoming exams, class-now, weather, AQI.

**Auth:** `TISAuth` + `BBAuth` (for deadlines/exams). Weather and AQI are public.

---

## CLI

```bash
sustech context                    # terse output (default)
sustech context --level normal     # more detail
sustech context --level verbose    # everything
sustech context --json             # JSON output
```

For AI agents, use the `sustech` command directly:

```bash
sustech context --json
```

---

## Python API

```python
from sustech_survival import Context, Level

ctx = Context(level=Level.NORMAL)
print(ctx.to_str())              # human-readable
data = ctx.to_dict()             # structured
```

### Time simulation

```python
from sustech_survival import Context

ctx = Context(dt="2026-09-01")   # simulate the start of fall semester
```

## Selecting the next exam or course session

`fetch_next_exam(now=...)` and `Context(dt=...).next_exam` skip exams whose end has passed and order
same-day exams by start time. Explicit TIS exam times win over class periods, including ranges
written with `-`, `~` or a dash. Missing clock values fall back independently to valid exam period
bounds; an unknown end stays eligible until the end of its campus date. Undated exams sort after
dated ones. Timetable placement still requires a valid explicit exam clock; selection fallback
never fabricates a timed event for an unknown exam time.

`course_when(query, "next", now=...)` includes an in-progress session but excludes one at or after
its end. Unknown final periods stay eligible for the whole day. Naive clocks mean campus time;
aware injected clocks are normalized to UTC+8. The `last` date-based behavior is unchanged.
Evaluation reads now share one ensured TIS session; slot-time reads use `ensure()` instead of
forcing another login. No course registration or evaluation is submitted by these reads.
