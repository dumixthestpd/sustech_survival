"""
Tests for the new sustech_survival.context module.

Covers:
  - Context() construction and level handling
  - Sync fields (date, time_24h, week, weekday, class_now)
  - Lazy I/O fields (weather_cond, aqi, library_status, next_deadline, next_eval)
  - to_str(level=...) tiered rendering
  - to_dict(level=...) tiered dict
  - __str__ defaults to instance level
  - OVERRIDE_TIME / dt injection for deterministic tests
"""
from __future__ import annotations

from datetime import date, datetime
from unittest.mock import patch

import pytest

from sustech_survival import context as context_module
from sustech_survival.calendar import AcademicCalendar
from sustech_survival.context import (
    CHINA_TZ,
    ACADEMIC_CALENDARS,
    HOLIDAY_DATA,
    Context,
    Level,
    OVERRIDE_TIME,
    fetch_weather,
    fetch_aqi,
    fetch_library_status,
    fetch_next_deadline,
    fetch_next_eval,
    get_academic_info,
    is_holiday,
    now_,
)


# The academic calendar is pinned for this whole directory by conftest.py:
# raw.githubusercontent.com took 21-64 s per file from this machine, and a
# failed load left nothing cached, so each test paid for it again.


# --- Construction & level handling -----------------------------------------

def test_context_default_level_is_normal():
    ctx = Context()
    assert ctx.level == Level.NORMAL


def test_context_accepts_string_level():
    assert Context(level="terse").level == Level.TERSE
    assert Context(level="normal").level == Level.NORMAL
    assert Context(level="verbose").level == Level.VERBOSE


def test_context_accepts_enum_level():
    assert Context(level=Level.TERSE).level == Level.TERSE


def test_context_rejects_unknown_level():
    with pytest.raises(ValueError):
        Context(level="invalid")


# --- Sync fields with fixed time -------------------------------------------

def test_sync_fields_with_fixed_dt():
    """A pinned dt should produce deterministic sync output."""
    fixed = datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ)
    ctx = Context(level="terse", dt=fixed)
    assert ctx.date == "2026-05-29"
    assert ctx.time_24h == "14:30"
    # May 29 2026 is a Friday in week 14 of 2026 Spring
    assert ctx.day == "Friday"
    # Week count is sync; 2026 Spring starts 2026-02-24
    # Feb 24 = week 1; Mar 2 = week 2; ... May 29 is week 14
    assert ctx.week == "14"


def test_sync_fields_with_unix_time():
    fixed = datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ).timestamp()
    ctx = Context(level="terse", time=fixed)
    assert ctx.date == "2026-05-29"
    assert ctx.time_24h == "14:30"


def test_holiday_field_returns_known_holiday(pinned_2026_calendar):
    fixed = datetime(2026, 5, 1, 12, 0, tzinfo=CHINA_TZ)
    ctx = Context(level="terse", dt=fixed)
    # Name comes from the academic calendar (校历), not an English snapshot.
    assert ctx.holiday == "劳动节"


def test_holiday_field_returns_empty_for_normal_day():
    fixed = datetime(2026, 5, 13, 12, 0, tzinfo=CHINA_TZ)  # a Wednesday
    ctx = Context(level="terse", dt=fixed)
    assert ctx.holiday == ""


# --- Level-filtered dict ---------------------------------------------------

def test_to_dict_terse_excludes_io_fields():
    ctx = Context(level="terse", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    _pre_cache_schedule_reminder(ctx)
    d = ctx.to_dict(level="terse")
    assert d["date"] == "2026-05-29"
    assert d["time"] == "14:30"
    assert d["week"] == "14"
    # Normal/verbose fields are NOT in terse dict
    for k in ("next_deadline", "next_eval", "weather_cond", "aqi", "library_status"):
        assert k not in d, f"terse dict should not include {k}"


def test_to_dict_normal_includes_deadlines_but_not_weather():
    ctx = Context(level="normal", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    _pre_cache_schedule_reminder(ctx)
    with patch("sustech_survival.context.fetch_next_deadline", return_value=None), \
         patch("sustech_survival.context.fetch_next_eval", return_value=None):
        d = ctx.to_dict(level="normal")
    # Terse fields present
    assert "date" in d and "time" in d and "week" in d
    # Normal fields present (keys, values may be None)
    assert "next_deadline" in d
    assert "next_eval" in d
    # Verbose fields NOT in normal dict
    assert "weather_cond" not in d
    assert "aqi" not in d
    assert "library_status" not in d


def test_to_dict_verbose_includes_everything():
    ctx = Context(level="verbose", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    _pre_cache_schedule_reminder(ctx)
    with patch("sustech_survival.context.fetch_weather", return_value=None), \
         patch("sustech_survival.context.fetch_aqi", return_value=None), \
         patch("sustech_survival.context.fetch_library_status", return_value="Unknown"), \
         patch("sustech_survival.context.fetch_next_deadline", return_value=None), \
         patch("sustech_survival.context.fetch_next_eval", return_value=None):
        d = ctx.to_dict(level="verbose")
    # Sync + normal + verbose
    for k in ("date", "time", "week", "weekday", "class_now",
              "next_deadline", "next_eval",
              "weather_cond", "aqi", "library_status"):
        assert k in d, f"verbose dict missing {k}"


# --- Level-filtered to_str -------------------------------------------------

def _pre_cache_schedule_reminder(ctx):
    """Pre-set the schedule reminder cache so to_str doesn't hit TIS auth."""
    # The cache key format is sr_{YYYYMMDDHHMM} — see class_now property
    object.__setattr__(ctx, f"sr_{ctx.dt.strftime('%Y%m%d%H%M')}", {})


def test_to_str_terse_does_no_io():
    """to_str(level='terse') must not trigger any I/O calls."""
    ctx = Context(level="terse", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    _pre_cache_schedule_reminder(ctx)
    with patch("sustech_survival.context.fetch_weather") as mock_w, \
         patch("sustech_survival.context.fetch_aqi") as mock_a, \
         patch("sustech_survival.context.fetch_library_status") as mock_l, \
         patch("sustech_survival.context.fetch_next_deadline") as mock_d, \
         patch("sustech_survival.context.fetch_next_eval") as mock_e, \
         patch("sustech_survival.context.get_schedule_reminder") as mock_sr:
        s = ctx.to_str(level="terse")
        mock_w.assert_not_called()
        mock_a.assert_not_called()
        mock_l.assert_not_called()
        mock_d.assert_not_called()
        mock_e.assert_not_called()
        # Schedule reminder is also pre-cached, so this is a defense-in-depth check
        mock_sr.assert_not_called()
    assert "2026-05-29" in s
    assert "Friday" in s


def test_to_str_normal_triggers_deadline_io():
    """to_str(level='normal') should call deadline + eval fetchers."""
    ctx = Context(level="normal", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    _pre_cache_schedule_reminder(ctx)
    with patch("sustech_survival.context.fetch_weather") as mock_w, \
         patch("sustech_survival.context.fetch_aqi") as mock_a, \
         patch("sustech_survival.context.fetch_library_status") as mock_l, \
         patch("sustech_survival.context.fetch_next_deadline", return_value=None) as mock_d, \
         patch("sustech_survival.context.fetch_next_eval", return_value=None) as mock_e, \
         patch("sustech_survival.context.get_schedule_reminder") as mock_sr:
        s = ctx.to_str(level="normal")
        mock_d.assert_called_once()
        mock_e.assert_called_once()
        mock_w.assert_not_called()
        mock_a.assert_not_called()
        mock_l.assert_not_called()
    assert "2026-05-29" in s


def test_to_str_verbose_triggers_all_io():
    """to_str(level='verbose') should call all I/O fetchers."""
    ctx = Context(level="verbose", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    _pre_cache_schedule_reminder(ctx)
    with patch("sustech_survival.context.fetch_weather", return_value=None) as mock_w, \
         patch("sustech_survival.context.fetch_aqi", return_value=None) as mock_a, \
         patch("sustech_survival.context.fetch_library_status", return_value="Unknown") as mock_l, \
         patch("sustech_survival.context.fetch_next_deadline", return_value=None) as mock_d, \
         patch("sustech_survival.context.fetch_next_eval", return_value=None) as mock_e, \
         patch("sustech_survival.context.get_schedule_reminder") as mock_sr:
        s = ctx.to_str(level="verbose")
        mock_d.assert_called_once()
        mock_e.assert_called_once()
        # Library is always called in verbose
        mock_l.assert_called_once()
    assert "2026-05-29" in s


# --- __str__ default behavior ----------------------------------------------

def test_dunder_str_uses_instance_level():
    """__str__ should render at the instance's level, not always terse."""
    ctx = Context(level="terse", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    _pre_cache_schedule_reminder(ctx)
    with patch("sustech_survival.context.fetch_next_deadline") as mock_d, \
         patch("sustech_survival.context.fetch_next_eval") as mock_e, \
         patch("sustech_survival.context.get_schedule_reminder") as mock_sr:
        s = str(ctx)
        mock_d.assert_not_called()
        mock_e.assert_not_called()
    assert "2026-05-29" in s


def test_to_str_with_explicit_level_overrides_instance():
    """to_str(level='terse') should respect explicit level, not instance level."""
    ctx = Context(level="verbose", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    _pre_cache_schedule_reminder(ctx)
    with patch("sustech_survival.context.fetch_weather") as mock_w, \
         patch("sustech_survival.context.fetch_aqi") as mock_a, \
         patch("sustech_survival.context.fetch_library_status") as mock_l, \
         patch("sustech_survival.context.fetch_next_deadline") as mock_d, \
         patch("sustech_survival.context.fetch_next_eval") as mock_e, \
         patch("sustech_survival.context.get_schedule_reminder") as mock_sr:
        s = ctx.to_str(level="terse")
        # Explicit terse should NOT trigger I/O
        mock_w.assert_not_called()
        mock_a.assert_not_called()
        mock_l.assert_not_called()
        mock_d.assert_not_called()
        mock_e.assert_not_called()


# --- Lazy I/O properties ---------------------------------------------------

def test_lazy_io_properties_return_none_on_failure():
    """I/O properties should return None (or 'unavailable') when fetch fails."""
    ctx = Context(level="verbose", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    with patch("sustech_survival.context.fetch_weather", return_value=None), \
         patch("sustech_survival.context.fetch_aqi", return_value=None), \
         patch("sustech_survival.context.fetch_library_status", return_value="Unknown"), \
         patch("sustech_survival.context.fetch_next_deadline", return_value=None), \
         patch("sustech_survival.context.fetch_next_eval", return_value=None):
        # Weather/AQI on failure
        assert ctx.weather_cond == "unavailable"
        assert ctx.aqi is None
        # Library returns "Unknown" on failure per existing behavior
        assert ctx.library_status == "Unknown"
        # Deadlines return None
        assert ctx.next_deadline is None
        assert ctx.next_eval is None


def test_lazy_io_cached_after_first_access():
    """Once fetched, I/O properties should be cached (not re-fetched)."""
    ctx = Context(level="verbose", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    with patch("sustech_survival.context.fetch_weather", return_value={"condition": "Clear", "icon": "☀️", "temp_c": 25, "feels_like": 26, "humidity": 60, "wind_kmh": 5, "precipitation_mm": 0}) as mock_w:
        _ = ctx.weather_cond
        _ = ctx.weather_cond  # second access
        assert mock_w.call_count == 1


# --- Module exports --------------------------------------------------------

def test_china_tz_is_utc_plus_8():
    from datetime import timedelta
    assert CHINA_TZ.utcoffset(None) == timedelta(hours=8)


def test_academic_calendars_has_known_semesters():
    assert "2026 Spring" in ACADEMIC_CALENDARS
    assert "2025 Fall" in ACADEMIC_CALENDARS


def test_holiday_data_has_known_years():
    assert 2025 in HOLIDAY_DATA
    assert 2026 in HOLIDAY_DATA


# --- Helper functions ------------------------------------------------------

def test_get_academic_info_for_known_semester():
    fixed = datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ)
    week_str, phase_str, label = get_academic_info(fixed)
    assert week_str == "14"
    assert "2026 Spring" in phase_str
    assert "Week 14" in label


def test_get_academic_info_outside_semester():
    fixed = datetime(2026, 7, 15, 14, 30, tzinfo=CHINA_TZ)
    week_str, phase_str, label = get_academic_info(fixed)
    assert week_str == "—"
    assert "Vacation" in phase_str or "Vacation" in label


def test_is_holiday_known_date(pinned_2026_calendar):
    fixed = datetime(2026, 5, 1, 12, 0, tzinfo=CHINA_TZ)
    assert is_holiday(fixed) == "劳动节"   # name from the academic calendar


def test_previous_year_calendar_does_not_answer_for_a_spring_date(monkeypatch, make_calendar):
    """A failed fetch for the date's own year must not borrow another year.

    Regression: 2026-05-01 came back as "" (no holiday) because the 2025
    calendar — which knows nothing about 2026 — was returned when the 2026 fetch
    failed. That case now yields None, so the bundled snapshot is used instead.
    """
    saved = dict(context_module._CALENDAR_CACHE)
    context_module._CALENDAR_CACHE.clear()

    def fake_load(year, *args, **kwargs):
        if year == 2026:
            raise RuntimeError("calendar unavailable")
        return make_calendar(2025)

    monkeypatch.setattr(
        "sustech_survival.calendar.AcademicCalendar.load", staticmethod(fake_load)
    )
    try:
        assert context_module._calendar_for(date(2026, 5, 1)) is None
        # January does belong to the previous academic year's fall term.
        assert context_module._calendar_for(date(2026, 1, 5)) is not None
    finally:
        context_module._CALENDAR_CACHE.clear()
        context_module._CALENDAR_CACHE.update(saved)


@pytest.mark.live
def test_holiday_name_comes_from_the_real_calendar():
    """The live 校历 payload spells 2026-05-01 劳动节 (network; live-marked)."""
    saved = dict(context_module._CALENDAR_CACHE)
    context_module._CALENDAR_CACHE.clear()
    try:
        assert is_holiday(datetime(2026, 5, 1, 12, 0, tzinfo=CHINA_TZ)) == "劳动节"
    finally:
        context_module._CALENDAR_CACHE.clear()
        context_module._CALENDAR_CACHE.update(saved)


def test_is_holiday_normal_weekday():
    fixed = datetime(2026, 5, 13, 12, 0, tzinfo=CHINA_TZ)
    assert is_holiday(fixed) == ""


# --- OVERRIDE_TIME ---------------------------------------------------------

def test_override_time_changes_now():
    """When OVERRIDE_TIME is set, now_() returns that time."""
    fixed_ts = datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ).timestamp()
    try:
        from sustech_survival import context as ctx_mod
        ctx_mod.OVERRIDE_TIME = fixed_ts
        n = now_()
        assert n.date().isoformat() == "2026-05-29"
        assert n.hour == 14 and n.minute == 30
    finally:
        from sustech_survival import context as ctx_mod
        ctx_mod.OVERRIDE_TIME = None


# --- fetch_next_exam (Q8: bb ddl + tis exams correlated in context) -----

BEFORE_JUNE_EXAMS = datetime(2026, 6, 1, 9, 0, tzinfo=CHINA_TZ)


def _exam(name: str, day: str, slot: str, ks: str = "1", js: str = "2") -> dict:
    return {"KCMC": name, "KCDM": name, "KSRQ": day, "KSJTSJ": slot,
            "KSJC": ks, "JSJC": js, "JXLMC": "A", "JXCDMC": "1"}


def _next_exam(exams: list, now: datetime):
    from sustech_survival.context import fetch_next_exam
    with patch("sustech_survival.sso.TISAuth.ensure", return_value=(True, "")), \
         patch("sustech_survival.tis.exams.fetch_exams", return_value=exams):
        return fetch_next_exam(now=now)


def test_fetch_next_exam_returns_nearest_exam():
    """fetch_next_exam should return the first (nearest-by-date) exam."""
    from sustech_survival.context import fetch_next_exam
    fake_exams = [
        {"KCMC": "高等数学", "KCDM": "MA101", "KSRQ": "2026-06-20",
         "KSJTSJ": "09:00-11:00", "KSJC": "1", "JSJC": "2",
         "JXLMC": "主楼", "JXCDMC": "301", "XIAOQUBMC": "一期校区",
         "KSSJDMC": "期末考试", "XQJMC": "周六", "XQJMC_EN": "Saturday"},
        {"KCMC": "大学物理", "KCDM": "PHY101", "KSRQ": "2026-06-15",
         "KSJTSJ": "14:00-16:00", "KSJC": "5", "JSJC": "6",
         "JXLMC": "二教", "JXCDMC": "201", "XIAOQUBMC": "一期校区",
         "KSSJDMC": "期末考试", "XQJMC": "周一", "XQJMC_EN": "Monday"},
    ]
    with patch("sustech_survival.sso.TISAuth.ensure", return_value=(True, "")), \
         patch("sustech_survival.tis.exams.fetch_exams", return_value=fake_exams):
        result = fetch_next_exam(now=BEFORE_JUNE_EXAMS)

    # The earliest date is 2026-06-15 (大学物理)
    assert result is not None
    assert result["name"] == "大学物理"
    assert result["code"] == "PHY101"
    assert result["date"] == "2026-06-15"
    assert result["time_slot"] == "14:00-16:00"
    assert result["building"] == "二教"
    assert result["room"] == "201"
    assert result["exam_type"] == "期末考试"
    assert "第5-6节" == result["periods"]


def test_fetch_next_exam_returns_none_when_empty():
    """Empty exam list → None (matches fetch_next_deadline behavior)."""
    from sustech_survival.context import fetch_next_exam
    with patch("sustech_survival.sso.TISAuth.ensure", return_value=(True, "")), \
         patch("sustech_survival.tis.exams.fetch_exams", return_value=[]):
        assert fetch_next_exam() is None


def test_fetch_next_exam_sorts_by_date():
    """If TIS returns unsorted exams, fetch_next_exam should sort by KSRQ."""
    from sustech_survival.context import fetch_next_exam
    # NOTE: KSRQ is a string — string sort works for ISO YYYY-MM-DD
    fake_exams = [
        {"KCMC": "Later Exam", "KCDM": "X1", "KSRQ": "2026-12-20",
         "KSJTSJ": "09:00-11:00", "KSJC": "1", "JSJC": "2",
         "JXLMC": "A", "JXCDMC": "1"},
        {"KCMC": "Earlier Exam", "KCDM": "X2", "KSRQ": "2026-06-15",
         "KSJTSJ": "09:00-11:00", "KSJC": "1", "JSJC": "2",
         "JXLMC": "A", "JXCDMC": "1"},
    ]
    with patch("sustech_survival.sso.TISAuth.ensure", return_value=(True, "")), \
         patch("sustech_survival.tis.exams.fetch_exams", return_value=fake_exams):
        result = fetch_next_exam(now=BEFORE_JUNE_EXAMS)
    assert result["name"] == "Earlier Exam"


def test_fetch_next_exam_returns_auth_error_on_session_expired():
    """SessionExpired → {"error": "auth", "hint": ...} like fetch_next_deadline."""
    from sustech_survival.context import fetch_next_exam
    from sustech_survival.exceptions import SessionExpired
    with patch("sustech_survival.sso.TISAuth.ensure", return_value=(False, "TISAuth session not available")):
        result = fetch_next_exam()
    assert result is not None
    assert result["error"] == "auth"
    assert "sustech sso check" in result["hint"]


def test_context_next_exam_property_lazy_caches():
    """Context.next_exam should lazy-fetch once and cache."""
    from sustech_survival.context import Context, fetch_next_exam
    with patch("sustech_survival.context.fetch_next_exam",
               return_value={"name": "X", "code": "Y", "date": "2026-06-15",
                             "building": "A", "room": "1"}) as mock_f:
        ctx = Context(level="normal", dt=datetime(2026, 6, 10, 10, 0, tzinfo=CHINA_TZ))
        # First access triggers fetch
        first = ctx.next_exam
        # Second access uses cache
        second = ctx.next_exam
        assert first is second  # cached
        assert mock_f.call_count == 1
        assert first["name"] == "X"


def test_context_to_dict_normal_includes_next_exam():
    """The to_dict(normal) dict should include next_exam alongside next_deadline/eval."""
    from sustech_survival.context import Context
    ctx = Context(level="normal", dt=datetime(2026, 5, 29, 14, 30, tzinfo=CHINA_TZ))
    _pre_cache_schedule_reminder(ctx)
    with patch("sustech_survival.context.fetch_weather", return_value=None), \
         patch("sustech_survival.context.fetch_aqi", return_value=None), \
         patch("sustech_survival.context.fetch_next_deadline", return_value=None), \
         patch("sustech_survival.context.fetch_next_eval", return_value=None), \
         patch("sustech_survival.context.fetch_next_exam", return_value=None):
        d = ctx.to_dict(level="normal")
    assert "next_exam" in d
    assert "next_deadline" in d
    assert "next_eval" in d


# --- Shared TIS session (context eval / slot times) -------------------------

def test_fetch_next_eval_uses_shared_tis_session(monkeypatch):
    """fetch_next_eval must authenticate once and hand that session to evaluations.

    Regression: constructing TISAuthEval() without a session raised
    "No session — call ensure() first", the bare except swallowed it, and
    context never reported pending evaluations.
    """
    from sustech_survival import sso
    from sustech_survival.tis import eval as eval_module

    session = object()
    seen = {}

    class _Auth:
        def ensure(self):
            return True, ""

        @property
        def session(self):
            return session

    class _Eval:
        def evaluations(self, xnxq=None, status="all", *, session=None):
            seen["session"] = session
            seen["status"] = status
            return [{"course_name": "CS101", "lsjgzt": "0",
                     "evaluationName": "期末评价"}]

    monkeypatch.setattr(sso, "TISAuth", _Auth)
    monkeypatch.setattr(eval_module, "TISAuthEval", _Eval)

    out = fetch_next_eval()

    assert seen["session"] is session
    assert seen["status"] == "all"
    assert out is not None
    assert out["course"] == "CS101"
    assert out["name"].startswith("期末评价")


def test_fetch_next_eval_reports_auth_error(monkeypatch):
    """A failed ensure() must surface the auth hint instead of silently None."""
    from sustech_survival import sso
    from sustech_survival.tis import eval as eval_module

    class _Auth:
        def ensure(self):
            return False, "credentials invalid"

    class _Eval:
        def evaluations(self, *args, **kwargs):
            raise AssertionError("evaluations must not run without a session")

    monkeypatch.setattr(sso, "TISAuth", _Auth)
    monkeypatch.setattr(eval_module, "TISAuthEval", _Eval)

    assert fetch_next_eval() == {"error": "auth", "hint": "sustech sso check"}


def test_slot_times_reuses_cached_session(monkeypatch):
    """slot_times must call ensure() rather than forcing a fresh CAS login."""
    from sustech_survival import sso
    from sustech_survival.context import slot_times

    class _Resp:
        def json(self):
            return {"content": [{"xj": "1", "kssj": "08:00", "jssj": "08:50"}]}

    class _Session:
        def post(self, url, data=None, timeout=None):
            assert "queryKbjg" in url
            return _Resp()

    class _Auth:
        def ensure(self):
            return True, ""

        @property
        def session(self):
            return _Session()

    monkeypatch.setattr(sso, "TISAuth", _Auth)

    assert slot_times(3) == {1: ("08:00", "08:50")}


def test_fetch_next_exam_skips_exams_that_have_ended():
    """An exam on an earlier day is not the next exam (#43)."""
    exams = [_exam("Past", "2026-06-15", "09:00-11:00"),
             _exam("Future", "2026-06-20", "09:00-11:00")]
    now = datetime(2026, 6, 16, 9, 0, tzinfo=CHINA_TZ)
    assert _next_exam(exams, now)["name"] == "Future"


def test_fetch_next_exam_uses_time_of_day():
    """Same day: an exam that ended this morning is skipped, one in progress or
    later today is kept, and same-day exams are ordered by start time (#43)."""
    exams = [_exam("Afternoon", "2026-06-15", "14:00-16:00", "5", "6"),
             _exam("Evening", "2026-06-15", "19:00-21:00", "11", "12"),
             _exam("Morning", "2026-06-15", "09:00-11:00")]

    def at(hour: int, minute: int = 0) -> datetime:
        return datetime(2026, 6, 15, hour, minute, tzinfo=CHINA_TZ)

    assert _next_exam(exams, at(8))["name"] == "Morning"
    assert _next_exam(exams, at(10, 30))["name"] == "Morning"  # in progress
    assert _next_exam(exams, at(12))["name"] == "Afternoon"
    assert _next_exam(exams, at(16, 30))["name"] == "Evening"
    assert _next_exam(exams, at(21, 30)) is None


def test_fetch_next_exam_falls_back_to_period_times():
    """Without KSJTSJ the end time comes from the JSJC period (第2节 ends 09:45)."""
    exams = [_exam("Early", "2026-06-15", "", "1", "2"),
             _exam("Late", "2026-06-15", "", "3", "4")]
    assert _next_exam(exams, datetime(2026, 6, 15, 9, 40, tzinfo=CHINA_TZ))["name"] == "Early"
    assert _next_exam(exams, datetime(2026, 6, 15, 9, 50, tzinfo=CHINA_TZ))["name"] == "Late"


def test_fetch_next_exam_keeps_exam_without_a_time_until_its_day_ends():
    exams = [_exam("Untimed", "2026-06-15", "", "", "")]
    assert _next_exam(exams, datetime(2026, 6, 15, 23, 0, tzinfo=CHINA_TZ))["name"] == "Untimed"
    assert _next_exam(exams, datetime(2026, 6, 16, 0, 0, tzinfo=CHINA_TZ)) is None
