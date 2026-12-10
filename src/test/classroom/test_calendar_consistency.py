"""TIS week/date regressions, pinned independently of the machine's clock."""
from datetime import date

import pytest

from sustech_survival.calendar import AcademicCalendar, CalendarError
from sustech_survival.semester import Semester
from sustech_survival.tis.classroom.booking_schema import RowTicket, build_booking, _weekday_to_date
from sustech_survival.tis.classroom.live import current_week
from sustech_survival.tis.schedule_index import CourseSchedule


@pytest.mark.usefixtures("canonical_calendar")
def test_current_fall_booking_date_is_not_empty():
    # TIS queryzcbykssjjssj independently reports week14 for 2026-12-11.
    assert _weekday_to_date(14, 5, Semester("2026-2027", "1")) == ("2026-12-11", "2026-12-11")


@pytest.mark.usefixtures("canonical_calendar")
def test_fall_week_inference_uses_the_current_term():
    assert current_week("2026-2027", "1", today=date(2026, 12, 11)) == 14


@pytest.mark.usefixtures("canonical_calendar")
def test_schedule_start_does_not_fall_back_to_spring():
    assert CourseSchedule._resolve_semester_start("2026-2027", "1") == date(2026, 9, 7)
    assert CourseSchedule._label_from_xnxq("2026-2027", "1") == "2026 Fall"


@pytest.mark.usefixtures("canonical_calendar")
def test_spring_partial_week_matches_tis_instead_of_rounding_forward():
    # Live TIS: Feb25=week1, Mar2=week2, Jun28=week18.
    assert _weekday_to_date(2, 1, Semester("2025-2026", "2")) == ("2026-03-02", "2026-03-02")
    assert current_week("2025-2026", "2", today=date(2026, 6, 28)) == 18


@pytest.mark.usefixtures("canonical_calendar")
def test_booking_wire_gets_resolved_dates():
    app = build_booking(
        tickets=[RowTicket(room_code="FIX-ROOM", room_name="Fixture", weekday=5,
                           period_start=3, period_end=4, week="14")],
        semester=Semester("2026-2027", "1"), headcount=2, purpose="Fixture",
    )
    wire = app.to_api()
    assert wire["cdjymxlist"][0]["ksrq"] == "2026-12-11"
    assert wire["cdjymxlist"][0]["jsrq"] == "2026-12-11"
    assert wire["jtsjlist"][0]["xqj"] == "5"


def test_unknown_calendar_never_builds_a_blank_date_request(monkeypatch):
    def unavailable(*args, **kwargs):
        raise CalendarError("Unavailable fixture")
    monkeypatch.setattr(AcademicCalendar, "load", unavailable)
    with pytest.raises((CalendarError, ValueError), match="calendar|Calendar"):
        build_booking(
            tickets=[RowTicket(room_code="FIX-ROOM", weekday=1, period_start=1,
                               period_end=2, week="1")],
            semester=Semester("2031-2032", "1"), headcount=2, purpose="Fixture",
        )


@pytest.mark.usefixtures("canonical_calendar")
def test_explicit_schedule_term_controls_the_api_request(monkeypatch):
    calls = []
    def unexpected_current_term():
        pytest.fail("An explicit term must not need the current-term service")
    monkeypatch.setattr("sustech_survival.tis.schedule_index.current_semester", unexpected_current_term)
    monkeypatch.setattr("sustech_survival.tis.schedule_index.semester_schedule",
                        lambda xn, xq: calls.append((xn, xq)) or [])
    assert CourseSchedule(xn="2026-2027", xq="1").entries == []
    assert CourseSchedule(semester_label="2026 Fall").entries == []
    assert calls == [("2026-2027", "1"), ("2026-2027", "1")]


@pytest.mark.usefixtures("canonical_calendar")
def test_calendar_keeps_term_end_separate_from_exam_end(canonical_calendar):
    assert canonical_calendar.spring.final_end == date(2026, 6, 18)
    assert canonical_calendar.spring.semester_end == date(2026, 6, 30)
    assert current_week("2025-2026", "2", today=date(2026, 6, 30)) == 19
    assert current_week("2025-2026", "2", today=date(2026, 7, 1)) is None


@pytest.mark.usefixtures("canonical_calendar")
@pytest.mark.parametrize("xn,xq", [("2026-2029", "1"), ("2026-2027", "4"), ("bad", "1")])
def test_invalid_term_does_not_inherit_another_calendar(xn, xq):
    with pytest.raises(CalendarError):
        CourseSchedule._resolve_semester_start(xn, xq)


def test_explicit_booking_dates_work_without_a_calendar(monkeypatch):
    def unexpected_calendar(*args, **kwargs):
        pytest.fail("Explicit dates must not need the calendar service")
    monkeypatch.setattr(AcademicCalendar, "load", unexpected_calendar)
    app = build_booking(
        tickets=[RowTicket(room_code="FIX-ROOM", weekday=1, period_start=1,
                           period_end=2, week="1", start_date="2031-09-01",
                           end_date="2031-09-01")],
        semester=Semester("2031-2032", "1"), headcount=2, purpose="Fixture",
    )
    assert app.to_api()["cdjymxlist"][0]["ksrq"] == "2031-09-01"


@pytest.mark.usefixtures("canonical_calendar")
@pytest.mark.parametrize("day", ["2026-09-04", "2026-09-05", "2026-09-06"])
def test_registration_before_week_one_is_not_next_weeks_occupancy(day):
    assert current_week("2026-2027", "1", today=date.fromisoformat(day)) is None


def test_multi_ticket_booking_loads_calendar_once(canonical_calendar, monkeypatch):
    calls = []
    def load(*args, **kwargs):
        calls.append(args)
        return canonical_calendar
    monkeypatch.setattr(AcademicCalendar, "load", load)
    app = build_booking(
        tickets=[RowTicket(room_code=f"FIX-{i}", weekday=5, period_start=3,
                           period_end=4, week="14") for i in range(12)],
        semester=Semester("2026-2027", "1"), headcount=2, purpose="Fixture",
    )
    assert len(app.to_api()["cdjymxlist"]) == 12
    assert len(calls) == 1
