# TIS week/date alignment — verified 2026-12-11

## Verified behavior

Use `tis._calendar.semester_week_bounds(xn, xq)` for TIS classroom borrowing,
live classroom week inference, and personal schedule date indexing. It resolves
one exact TIS term through the existing `AcademicCalendar.load` loader, retaining
its cache/offline fallback behavior. The maintained calendar is community data;
the samples below were independently checked with an authenticated TIS session.

`POST /cdjy/queryzcbykssjjssj` is a read-only date-to-week query. Reuse
`VenueBorrowClient.query_week_bitmask(semester=..., start_date=...)`; do not
reimplement authentication. Its 34-character mask reserves position0; a `1`
at position14 denotes week14. Do not confuse this with the personal schedule
`ZC` parser, which has its own documented bit positions.

| Term | Date | TIS week |
| --- | --- | --- |
| 2026 Spring | 2026-02-25 | 1 |
| 2026 Spring | 2026-03-02 | 2 |
| 2026 Spring | 2026-04-04 | 6 |
| 2026 Spring | 2026-04-12 | 7 |
| 2026 Spring | 2026-06-28 | 18 |
| 2026 Fall | 2026-09-07 | 1 |
| 2026 Fall | 2026-12-11 | 14 |

Week1 is anchored on the Monday **on or before** `teaching_start`. A partial
first week counts. Holidays do not freeze or subtract weeks. The old June2026
inference from a room's borrowing distribution was incorrect: absence of a
week18 booking does not establish that today's week is17.

The calendar model preserves `semester_end` from the payload's `end`, separately
from `final_end`. Room week inference must not stop on the last exam day. This
addition does not change the existing day/classification API's exam-window rules.

## Failure and compatibility

A missing calendar must not silently substitute 2026 Spring or produce empty
`ksrq/jsrq`. Automatic booking dates raise `CalendarError`; current-week inference
returns `None`. Explicit booking start/end dates do not require calendar access.
The small legacy table remains an exact-term, logged fallback when the maintained
source is unavailable (notably historical 2025 Fall). It cannot cover an unknown
term. An explicit `acal` mapping remains available for offline week callers.

Explicit `CourseSchedule` labels or `xn/xq` control both the calendar and actual
schedule fetch. Default shortcuts use the current TIS term instead of a fixed
Spring label. The unrelated library discussion-room reservation flow is unchanged.

## Evidence and limits

Frozen public 2026 JSON fixtures originate at `dumixthestpd/sustech-calendar`,
commit `e5e102c74670eba53c187d3f98b3f97921dbf42a`; these are test data, not a
second production calendar. Regression cases cover current Fall, partial Spring
weeks, holidays, semester/exam boundaries, unknown terms, explicit schedule fetch
selection, and explicit dates with the calendar unavailable.

Authenticated CLI dry-run previews for 一教107 (`YJ-32`), week14 Thursday/Friday,
returned `2026-12-10` / `2026-12-11`, with week14 masks and one flat slot each.
An explicit Fall personal-schedule read returned22 rows with Sep7 week1 origin.
No application was saved or submitted. Read-only verification does not establish
server acceptance of a future real application. No release or version bump made.
