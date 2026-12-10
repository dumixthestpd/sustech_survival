"""Shared TIS week origin, using the package's maintained academic calendar."""
from datetime import date, timedelta
import logging
import re
from typing import NamedTuple

from sustech_survival.calendar import AcademicCalendar, CalendarError
from sustech_survival.semester import Semester


class SemesterWeekBounds(NamedTuple):
    week_one_monday: date
    start: date
    end: date


def semester_week_bounds(xn: str, xq: str, *, acal=None) -> SemesterWeekBounds:
    """Resolve one exact term; never substitute another term's dates.

    ``acal`` is an explicit legacy calendar override for offline callers.
    The small legacy table is otherwise used only when the maintained calendar
    cannot supply that exact term (e.g. historical 2025 Fall).
    """
    if not re.fullmatch(r"\d{4}-\d{4}", str(xn)) or str(xq) not in ("1", "2", "3"):
        raise CalendarError(f"Invalid calendar term: {xn!r}, {xq!r}")
    sem = Semester(xn, str(xq))
    if sem.cohort_year != sem.end_year + 1:
        raise CalendarError(f"Invalid calendar academic year: {xn!r}")
    if acal is None:
        year = sem.end_year if sem.xq == "1" else sem.cohort_year
        try:
            calendar = AcademicCalendar.load(year)
            term = getattr(calendar, sem.season.value, None)
            if term is None or term.tis != sem.tis:
                raise CalendarError(f"Calendar has no term {sem.human}")
            return SemesterWeekBounds(term.date_of(1, 0), term.sign_in, term.semester_end)
        except CalendarError as error:
            from sustech_survival.context import ACADEMIC_CALENDARS
            acal = ACADEMIC_CALENDARS
            if sem.human not in acal:
                raise CalendarError(f"Calendar unavailable for {sem.human}") from error
            logging.getLogger(__name__).warning(
                "Calendar unavailable for %s; using its legacy calendar entry", sem.human
            )
    record = acal.get(sem.human)
    if record is None:
        raise CalendarError(f"Calendar unavailable for {sem.human}")
    start = date.fromisoformat(record["semester_start"])
    teaching_start = date.fromisoformat(record.get("teaching_start", record["semester_start"]))
    return SemesterWeekBounds(
        teaching_start - timedelta(days=teaching_start.weekday()),
        start, date.fromisoformat(record["semester_end"]),
    )
