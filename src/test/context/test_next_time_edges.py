"""Time selection boundaries beyond the contributor's original regressions."""

from datetime import datetime, date, timezone
from unittest.mock import patch
import pytest
from sustech_survival.context import CHINA_TZ, fetch_next_exam
from sustech_survival.context.courses import course_when


def exam(**overrides):
    return {
        "KCMC": "Example",
        "KSRQ": "2026-11-29",
        "KSJTSJ": "09:00-11:00",
        "KSJC": "1",
        "JSJC": "2",
        **overrides,
    }


def select(rows, hour=10, minute=0):
    with patch("sustech_survival.sso.TISAuth.ensure", return_value=(True, "")), patch(
        "sustech_survival.tis.exams.fetch_exams", return_value=rows
    ):
        return fetch_next_exam(now=datetime(2026, 11, 29, hour, minute, tzinfo=CHINA_TZ))


@pytest.mark.parametrize("separator", ["~", "～", "—", "至"])
def test_explicit_exam_range_wins_over_class_periods(separator):
    assert select([exam(KSJTSJ="09:00" + separator + "11:00")])["name"] == "Example"


@pytest.mark.parametrize("raw", ["", None, 42])
def test_invalid_start_period_does_not_hide_valid_end(raw):
    assert select([exam(KSJTSJ=raw, KSJC="invalid", JSJC="2")]) is None


def test_exact_exam_end_is_excluded():
    assert select([exam()], 11) is None
    assert select([exam()], 10, 59)["name"] == "Example"


def test_reversed_unknown_exam_time_stays_until_end_of_day():
    assert select([exam(KSJTSJ="11:00-09:00", KSJC=None, JSJC=None)], 18)


def test_unknown_exam_date_does_not_crash_or_displace_dated_exam():
    assert select([exam(KSRQ=42), exam(KSRQ=None), exam()])["date"] == "2026-11-29"


@pytest.mark.parametrize("end,expected", [(99, True), (2, False)])
def test_course_unknown_end_is_not_inferred_from_start(end, expected):
    session = {"course": "Example", "date": date(2026, 11, 29), "periods": (1, end), "week": 1}
    data = {"course": "Example", "sessions": [session], "zc_now": 1}
    with patch("sustech_survival.context.courses._load", return_value=data):
        result = course_when("Example", "next", now=datetime(2026, 11, 29, 12, tzinfo=CHINA_TZ))
    assert (result["session"] is not None) is expected


def test_injected_utc_clock_reaches_anchor_as_campus_date():
    from sustech_survival.context.courses import _load

    with patch("sustech_survival.tis.schedule.current_week", return_value=1), patch(
        "sustech_survival.tis.schedule.semester_schedule", return_value=[]
    ), patch("sustech_survival.context.courses.match_courses", return_value=["Example"]), patch(
        "sustech_survival.context.courses._anchor_monday", return_value=date(2026, 11, 30)
    ) as anchor:
        _load("Example", datetime(2026, 11, 29, 16, 30, tzinfo=timezone.utc))
    anchor.assert_called_once_with(1, date(2026, 11, 30))
