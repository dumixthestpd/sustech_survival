"""
Tests for sustech_survival.tis.classroom.live — TIS 场地课表 (per-room schedule).

These tests cover offline parsing + integration with the live client.
The integration tests use a mock session that returns canned API responses,
so they don't hit the live TIS server.

Run: pytest src/test/test_live.py -v
Mark as offline: parser tests are pure offline.
Mark the @pytest.mark.live tests for live-server runs only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from sustech_survival.tis.classroom.live import (
    LiveOccupancyClient,
    RoomScheduleEntry,
    _first_full_week_start,
    _expand_week_pattern,
    block_to_period_range,
    current_period,
    current_semester,
    current_week,
    current_weekday_and_period,
    parse_key,
    parse_sksj,
    resolve_role_code,
)
from sustech_survival.tis.classroom.classroom import (
    BUILDING_ALIASES,
    ClassroomOccupancy,
    normalize_room_name,
)
from sustech_survival.semester import Semester


# -- Parser tests (pure offline) ---------------------------------------------


class TestParseKey:
    def test_basic(self):
        assert parse_key("xq7_jc6") == (7, 6)

    def test_monday(self):
        assert parse_key("xq1_jc1") == (1, 1)

    def test_invalid(self):
        assert parse_key("") is None
        assert parse_key("invalid") is None
        assert parse_key("xq_jc") is None
        assert parse_key("xq7") is None

    def test_non_integer(self):
        assert parse_key("xqA_jc1") is None
        assert parse_key("xq1_jcX") is None


class TestParseSksjBorrowing:
    def test_single_week(self):
        text = "【借用】[17周]\n使用人:李四\n联系电话:13811112222"
        p = parse_sksj(text)
        assert p["type"] == "borrowing"
        assert p["weeks"] == [17]
        assert p["borrower"] == "李四"
        assert p["phone"] == "13811112222"
        assert p["course_name"] is None

    def test_week_range(self):
        text = "【借用】[1-9周]\n使用人:张三\n联系电话:13900000000"
        p = parse_sksj(text)
        assert p["weeks"] == [1, 2, 3, 4, 5, 6, 7, 8, 9]

    def test_discrete_weeks(self):
        text = "【借用】[1,3,5周]\n使用人:李四\n联系电话:13500000000"
        p = parse_sksj(text)
        assert p["weeks"] == [1, 3, 5]

    def test_empty(self):
        p = parse_sksj("")
        assert p["type"] == "unknown"
        assert p["weeks"] == []
        assert p["borrower"] is None


class TestParseSksjCourse:
    def test_undergrad(self):
        text = "【本】人体微生态结构与功能[刘星吟][人体微生态结构与功能-01班-双语][9周][9-10节]"
        p = parse_sksj(text)
        assert p["type"] == "undergrad"
        assert p["weeks"] == [9]
        assert p["course_name"] == "人体微生态结构与功能"
        assert p["borrower"] is None
        assert p["phone"] is None

    def test_grad(self):
        text = "【研】蛋白质工程[Peter Pimpl][蛋白质工程-01班-英文][1-15周][3-4节]"
        p = parse_sksj(text)
        assert p["type"] == "grad"
        assert p["weeks"] == list(range(1, 16))
        assert p["course_name"] == "蛋白质工程"

    def test_mixed(self):
        text = "【研本】生物芯片设计及应用[李毅][生物芯片设计及应用-01班-英文][6周][5-6节]"
        p = parse_sksj(text)
        assert p["type"] == "mixed"
        assert p["weeks"] == [6]


class TestExpandWeekPattern:
    def test_single(self):
        assert _expand_week_pattern("5") == [5]

    def test_range(self):
        assert _expand_week_pattern("1-15") == list(range(1, 16))

    def test_discrete(self):
        assert _expand_week_pattern("1,3,5") == [1, 3, 5]

    def test_mixed(self):
        assert _expand_week_pattern("1-9,11-15") == [1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15]


# -- RoomScheduleEntry -------------------------------------------------------


class TestRoomScheduleEntry:
    def test_from_api_borrowing(self):
        raw = {
            "KCDM": "jy",
            "SKSJ": "【借用】[17周]\n使用人:李四\n联系电话:13811112222",
            "SKSJ_EN": "招生活动",
            "XB": 19,
            "KEY": "xq7_jc6",
        }
        e = RoomScheduleEntry.from_api(raw, cddm="YJ-123")
        assert e is not None
        assert e.is_borrowing
        assert e.weekday == 7
        assert e.period_start == 11
        assert e.period_end == 12
        assert e.overlaps(11)
        assert e.overlaps(12)
        assert not e.overlaps(6)
        assert e.weeks == [17]
        assert e.borrower == "李四"
        assert e.phone == "13811112222"
        assert e.purpose == "招生活动"

    def test_from_api_course(self):
        raw = {
            "KCDM": "MA111",
            "SKSJ": "【本】高等代数 II[陆康][高等代数 II-01班-中文][14周][5-6节]",
            "XB": 10,
            "KEY": "xq6_jc3",
        }
        e = RoomScheduleEntry.from_api(raw, cddm="YJ-123")
        assert e is not None
        assert e.is_course
        assert e.course_code == "MA111"
        assert e.course_name == "高等代数 II"
        assert e.period_start == 5
        assert e.period_end == 6
        assert e.weeks == [14]

    def test_from_api_invalid_key(self):
        raw = {"KCDM": "x", "SKSJ": "x", "KEY": "invalid"}
        assert RoomScheduleEntry.from_api(raw, cddm="X") is None

    def test_block_to_period_range(self):
        assert block_to_period_range(1) == (1, 2)
        assert block_to_period_range(5) == (9, 10)
        assert block_to_period_range(6) == (11, 12)
        assert block_to_period_range(9) == (9, 9)

    def test_active_on(self):
        e = RoomScheduleEntry(
            raw={}, cddm="X", weekday=3, period_start=5,
            weeks=[1, 2, 3, 5, 7], type="borrowing",
        )
        assert e.active_on(3, 3)
        assert e.active_on(5, 3)
        assert not e.active_on(4, 3)  # not in weeks
        assert not e.active_on(3, 4)  # wrong weekday

    def test_overlaps(self):
        e = RoomScheduleEntry(
            raw={}, cddm="X", weekday=3, period_start=9, period_end=10,
            weeks=[5], type="borrowing",
        )
        assert e.overlaps(9)
        assert e.overlaps(10)
        assert e.overlaps(8, 9)
        assert e.overlaps(10, 11)
        assert not e.overlaps(7, 8)
        assert not e.overlaps(11, 12)

    def test_when_str_single_week(self):
        e = RoomScheduleEntry(
            raw={}, cddm="X", weekday=3, period_start=5,
            weeks=[5], type="borrowing",
        )
        assert e.when_str == "5周 周三 第5节"

    def test_when_str_range(self):
        e = RoomScheduleEntry(
            raw={}, cddm="X", weekday=7, period_start=11, period_end=12,
            weeks=list(range(1, 16)), type="course",
        )
        assert e.when_str == "1-15周 周日 第11-12节"


# -- Time helpers ------------------------------------------------------------


class TestCurrentPeriod:
    def test_morning(self):
        assert current_period(8, 0) == 1
        assert current_period(8, 30) == 1
        assert current_period(9, 0) == 2

    def test_lunch_break(self):
        # Between 11:40 and 14:00 — no class period active
        assert current_period(12, 0) is None

    def test_afternoon(self):
        assert current_period(14, 30) == 5
        assert current_period(15, 0) == 6

    def test_evening(self):
        assert current_period(19, 30) == 9

    def test_night(self):
        assert current_period(23, 30) is None
        assert current_period(2, 0) is None


class TestCurrentWeekdayAndPeriod:
    def test_now(self):
        import datetime as dt
        when = dt.datetime(2026, 6, 28, 10, 30)  # Sunday 10:30 AM
        weekday, period = current_weekday_and_period(when)
        assert weekday == 7  # Sunday
        # 10:30 falls in period 3 (10:00-10:45)
        assert period == 3


# -- LiveOccupancyClient integration (mocked) -------------------------------


class TestLiveOccupancyClientMocked:
    @pytest.fixture
    def mock_session(self):
        sess = MagicMock()
        # querycdkbList response
        cdkb_resp = MagicMock()
        cdkb_resp.json.return_value = [
            {"KCDM": "jy",
             "SKSJ": "【借用】[17周]\n使用人:李四\n联系电话:13811112222",
             "SKSJ_EN": "招生活动", "XB": 19, "KEY": "xq7_jc6"},
            {"KCDM": "MA111",
             "SKSJ": "【本】高等代数 II[陆康][14周][5-6节]",
             "XB": 10, "KEY": "xq6_jc3"},
        ]
        cdkb_resp.text = json.dumps(cdkb_resp.json.return_value)
        cdkb_resp.status_code = 200
        cdkb_resp.raise_for_status = lambda: None

        sess.post.return_value = cdkb_resp
        return sess

    def test_query_room_returns_entries(self, mock_session, tmp_path):
        client = LiveOccupancyClient(cache_dir=tmp_path / "classroom" / "live")
        client._sess = mock_session
        entries = client.query_room("YJ-123", xn="2025-2026", xq="2",
                                     use_cache=False)
        assert len(entries) == 2
        assert entries[0].is_borrowing
        assert entries[1].is_course
        assert entries[0].borrower == "李四"
        assert entries[0].cddm == "YJ-123"

    def test_live_at_filters_by_weekday(self, mock_session, tmp_path):
        client = LiveOccupancyClient(cache_dir=tmp_path / "classroom" / "live")
        client._sess = mock_session
        entries = client.query_room("YJ-123", xn="2025-2026", xq="2",
                                     use_cache=False)
        # Filter for week=17, weekday=7 (Sunday) — should match entry 0
        hits = [e for e in entries if e.active_on(17, 7)]
        assert len(hits) == 1
        assert hits[0].is_borrowing
        # Filter for week=14, weekday=6 (Saturday) — should match entry 1
        hits = [e for e in entries if e.active_on(14, 6)]
        assert len(hits) == 1
        assert hits[0].is_course
        # No match for week=14, weekday=7 (Sunday) — entry 1 is Saturday
        hits = [e for e in entries if e.active_on(14, 7)]
        assert len(hits) == 0

    def test_cache_persists(self, mock_session, tmp_path):
        client = LiveOccupancyClient(cache_dir=tmp_path / "classroom" / "live")
        client._sess = mock_session
        # First call: hits mock_session
        client.query_room("YJ-123", xn="2025-2026", xq="2", use_cache=False)
        # Second call: should hit cache, not mock_session.post again
        client.query_room("YJ-123", xn="2025-2026", xq="2", use_cache=True)
        # mock_session.post called only once for cdkb (plus once for dq_xnxq)
        # but the second query_room uses cache
        # Actually first query also calls dq_xnxq because query_room calls _ensure_session
        # Wait, _ensure_session is mocked by _sess = mock_session, so post is only called
        # when query_room actually fires. query_room does NOT call dq_xnxq.
        # So post should be called once for cdkb
        cdkb_calls = sum(1 for call in mock_session.post.call_args_list
                          if 'cdkb' in str(call))
        assert cdkb_calls == 1

    def test_live_during_period_matches_block_periods(self, mock_session, tmp_path):
        client = LiveOccupancyClient(cache_dir=tmp_path / "classroom" / "live")
        client._sess = mock_session
        # xq7_jc6 maps to periods 11-12, not 6
        assert len(client.live_during_period("YJ-123", week=17, weekday=7, period=11, xn="2025-2026", xq="2")) == 1
        assert len(client.live_during_period("YJ-123", week=17, weekday=7, period=12, xn="2025-2026", xq="2")) == 1
        assert len(client.live_during_period("YJ-123", week=17, weekday=7, period=6, xn="2025-2026", xq="2")) == 0
        # xq6_jc3 [5-6节] matches periods 5 and 6
        assert len(client.live_during_period("YJ-123", week=14, weekday=6, period=5, xn="2025-2026", xq="2")) == 1
        assert len(client.live_during_period("YJ-123", week=14, weekday=6, period=6, xn="2025-2026", xq="2")) == 1

    # A cache file exactly as the pre-fix client wrote it: no "schema", the
    # KEY block number stored as period_start, no period_end field.
    LEGACY_BLOCK6_RAW = {
        "KCDM": "jy",
        "SKSJ": "【借用】[17周]\n使用人:李四\n联系电话:13811112222",
        "SKSJ_EN": "招生活动", "XB": 19, "KEY": "xq7_jc6",
    }
    LEGACY_BLOCK6_ENTRY = {
        "raw": LEGACY_BLOCK6_RAW, "cddm": "YJ-123", "weekday": 7,
        "period_start": 6, "weeks": [17], "type": "borrowing",
        "borrower": "李四", "phone": "13811112222", "course_code": "jy",
        "course_name": None, "purpose": "招生活动",
        "sksj_text": LEGACY_BLOCK6_RAW["SKSJ"],
    }

    def _write_cache(self, cache_dir, payload):
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / "2025-2026_2_YJ-123.json").write_text(
            json.dumps(payload, ensure_ascii=False))

    def test_migrates_legacy_block6_cache_entry(self, tmp_path):
        cache_dir = tmp_path / "classroom" / "live"
        self._write_cache(cache_dir, {
            "saved_at": 9999999999,
            "entries": [self.LEGACY_BLOCK6_ENTRY],
        })
        client = LiveOccupancyClient(cache_dir=cache_dir)
        client._ensure_session = MagicMock(side_effect=AssertionError("must not refetch"))
        entries = client.query_room("YJ-123", xn="2025-2026", xq="2")
        assert len(entries) == 1
        assert (entries[0].period_start, entries[0].period_end) == (11, 12)
        assert entries[0].borrower == "李四"
        # The legacy block number must no longer read as small period 6.
        kwargs = dict(week=17, weekday=7, xn="2025-2026", xq="2")
        assert client.live_during_period("YJ-123", period=6, **kwargs) == []
        assert len(client.live_during_period("YJ-123", period=11, **kwargs)) == 1
        assert len(client.live_during_period("YJ-123", period=12, **kwargs)) == 1

    def test_unmigratable_legacy_cache_is_a_miss(self, tmp_path):
        cache_dir = tmp_path / "classroom" / "live"
        entry = dict(self.LEGACY_BLOCK6_ENTRY, raw={})
        self._write_cache(cache_dir, {"saved_at": 9999999999, "entries": [entry]})
        client = LiveOccupancyClient(cache_dir=cache_dir)
        assert client._load_cache("YJ-123", "2025-2026", "2") is None

    def test_saved_cache_round_trips_with_schema(self, mock_session, tmp_path):
        cache_dir = tmp_path / "classroom" / "live"
        client = LiveOccupancyClient(cache_dir=cache_dir)
        client._sess = mock_session
        client.query_room("YJ-123", xn="2025-2026", xq="2", use_cache=False)
        payload = json.loads((cache_dir / "2025-2026_2_YJ-123.json").read_text())
        assert payload["schema"] == 2
        loaded = client._load_cache("YJ-123", "2025-2026", "2")
        assert [(e.period_start, e.period_end) for e in loaded] == [(11, 12), (5, 6)]


class TestResolveRoleCode:
    def test_from_user_me_list(self):
        sess = MagicMock()
        sess.headers = {}
        resp = MagicMock(status_code=200)
        resp.json.return_value = {"rolecode": ["01"], "role": [{"jsdm": "01"}]}
        sess.get.return_value = resp
        assert resolve_role_code(sess) == "01"
        assert sess.headers["RoleCode"] == "01"
        # Cached in headers on second call
        sess.get.reset_mock()
        assert resolve_role_code(sess) == "01"
        sess.get.assert_not_called()

    def test_from_user_me_envelope_role_fallback(self):
        sess = MagicMock()
        sess.headers = {}
        resp = MagicMock(status_code=200)
        resp.json.return_value = {"code": 200, "content": {"role": [{"jsdm": "02"}]}}
        sess.get.return_value = resp
        assert resolve_role_code(sess) == "02"
        assert sess.headers["RoleCode"] == "02"

    def test_real_requests_session_headers_are_reused_and_cached(self):
        import requests

        sess = requests.Session()
        assert not isinstance(sess.headers, dict)  # CaseInsensitiveDict
        resp = MagicMock(status_code=200)
        resp.json.return_value = {"rolecode": ["01"]}
        sess.get = MagicMock(return_value=resp)  # no network

        assert resolve_role_code(sess) == "01"
        assert resolve_role_code(sess) == "01"
        assert sess.get.call_count == 1
        assert sess.headers["RoleCode"] == "01"
        assert sess.headers["rolecode"] == "01"

    def test_real_requests_session_preset_header_skips_user_me(self):
        import requests

        sess = requests.Session()
        sess.headers["RoleCode"] = "02"
        sess.get = MagicMock()
        assert resolve_role_code(sess) == "02"
        sess.get.assert_not_called()

    def test_current_semester_uses_resolved_role_code(self):
        sess = MagicMock()
        sess.headers = {}
        me_resp = MagicMock(status_code=200)
        me_resp.json.return_value = {"rolecode": ["01"]}
        sess.get.return_value = me_resp
        sem_resp = MagicMock(status_code=200)
        sem_resp.json.return_value = {"content": {"XN": "2026-2027", "XQ": "1"}}
        sess.post.return_value = sem_resp

        sem = current_semester(sess)
        assert sem.xn == "2026-2027"
        assert sem.xq == "1"
        assert sess.post.call_args.kwargs["headers"]["RoleCode"] == "01"


class TestClassroomOccupancyLiveIntegration:
    @pytest.mark.parametrize("semester", [Semester("2026-2027", "1"), Semester("2025-2026", "2")])
    def test_didian_indexed_semester_payload_resolves_rooms_and_reuses_cache(
        self, tmp_path, monkeypatch, semester,
    ):
        live_sess = MagicMock()
        live_sess.headers = {"RoleCode": "01"}
        rooms = [{"dm": f"FIX-{i}", "mc": f"测试教室{i}", "zws": "40"} for i in range(50)]
        rooms.append({"dm": "FIX-ZH102", "mc": "智华楼102", "zws": "60", "kxzc": "1" * 34})

        def catalog_response(url, *, data, headers, timeout):
            assert url == "https://tis.sustech.edu.cn/component/queryDiDian"
            assert headers["RoleCode"] == "01"
            params = dict(data)
            assert params["hlct"] == "0"
            assert params["pageSize"] == "50"
            assert params["xn"] == semester.xn
            assert params["xq"] == semester.xq
            required = {
                "sysj[0].zc": "1",
                "sysj[0].xn": semester.xn,
                "sysj[0].xq": semester.xq,
            }
            # Reproduce TIS's HTTP 200 / empty body for the incomplete form.
            if any(params.get(key) != value for key, value in required.items()):
                return MagicMock(text="", status_code=200)
            assert all(sum(key == field for key, _ in data) == 1 for field in required)
            page = int(params["pageNum"])
            payload = {"total": len(rooms), "list": rooms[(page - 1) * 50:page * 50]}
            response = MagicMock(text=json.dumps(payload), status_code=200)
            response.json.return_value = payload
            return response

        live_sess.post.side_effect = catalog_response
        live_client = LiveOccupancyClient(cache_dir=tmp_path / "live")
        live_client._sess = live_sess
        monkeypatch.setattr(
            sys.modules[ClassroomOccupancy.__module__].time, "sleep", lambda _: None,
        )
        occupancy = ClassroomOccupancy(
            semester=semester, live_client=live_client, cache_dir=tmp_path,
        )
        monkeypatch.setattr(
            occupancy._cache_helper, "cache_path", lambda *parts: tmp_path.joinpath(*parts),
        )
        assert occupancy._room_code_for_name("三教102") == "FIX-ZH102"
        assert live_sess.post.call_count == 2
        cache_file = tmp_path / "classroom" / "live" / f"didian_{semester.xn}_{semester.xq}.json"
        assert json.loads(cache_file.read_text())["rooms"] == rooms

        # A fresh client resolves the same alias from disk, without another request.
        cached = ClassroomOccupancy(
            semester=semester, live_client=live_client, cache_dir=tmp_path,
        )
        assert cached._room_code_for_name("智华102") == "FIX-ZH102"
        assert live_sess.post.call_count == 2

    def test_live_rooms_free_at_and_didian_no_empty_cache(self, tmp_path, monkeypatch):
        live_sess = MagicMock()
        live_sess.headers = {"RoleCode": "01"}
        # First _query_didian_catalog call returns empty; must NOT cache empty list
        empty_resp = MagicMock(text="", status_code=200)
        live_sess.post.return_value = empty_resp

        lc = LiveOccupancyClient(cache_dir=tmp_path / "live")
        lc._sess = live_sess
        co = ClassroomOccupancy(
            xn="2026-2027", xq="1", live_client=lc, cache_dir=tmp_path,
        )
        monkeypatch.setattr(co._cache_helper, "cache_path", lambda *parts: tmp_path.joinpath(*parts))
        assert co._query_didian_catalog() == []
        assert not (tmp_path / "classroom" / "live" / "didian_2026-2027_1.json").exists()

        # Now return one room and verify live_rooms_free_at checks period_end overlap
        didian_resp = MagicMock(
            text='{"list":[{"dm":"YJ-227","mc":"一教227","zws":60}],"total":1}',
            status_code=200,
        )
        didian_resp.json.return_value = {
            "list": [{"dm": "YJ-227", "mc": "一教227", "zws": 60}],
            "total": 1,
        }
        cdkb_resp = MagicMock(text="[...]", status_code=200)
        cdkb_resp.json.return_value = [{
            "KCDM": "jy",
            "SKSJ": "【借用】[13周]\n使用人:\n联系电话:13800000000",
            "KEY": "xq7_jc5",
        }]
        live_sess.post.side_effect = [didian_resp, cdkb_resp]

        # xq7_jc5 covers periods 9-10 -> period 10 is busy, period 11 is free
        assert co.live_rooms_free_at(week=13, day=7, period_start=10, period_end=10) == []
        assert co.live_rooms_free_at(week=13, day=7, period_start=11, period_end=11) == ["一教227"]
        assert co.xn == "2026-2027"
        assert co.xq == "1"


# -- Building name aliases (verified 2026-06-28) -----------------------------


class TestNormalizeRoomName:
    """Prefix aliasing: 三教 / 智华 → 智华楼.

    Key cases:
      - Longest-prefix match wins (智华楼 vs 智华) to avoid '智华楼楼102'.
      - Self-aliasing canonical name keeps it as-is.
      - Non-aliased names pass through (一教, 二教, etc.).
    """

    def test_sanjiao_to_zhihua(self):
        assert normalize_room_name("三教102") == "智华楼102"

    def test_short_zhihua_to_zhihua(self):
        assert normalize_room_name("智华102") == "智华楼102"

    def test_canonical_unchanged(self):
        # The 智华楼→智华楼 self-alias + longest-prefix-first sort means
        # '智华楼102' stays as '智华楼102' (NOT '智华楼楼102').
        assert normalize_room_name("智华楼102") == "智华楼102"

    def test_no_double_up_on_canonical(self):
        """Regression for the original bug: '智华楼' was being matched as
        a prefix of itself, then '智华' was being matched inside, giving
        '智华楼楼'.
        """
        assert "楼楼" not in normalize_room_name("智华楼102")
        assert "楼楼" not in normalize_room_name("智华楼")
        assert "楼楼" not in normalize_room_name("智华楼A201")

    def test_non_aliased_unchanged(self):
        assert normalize_room_name("一教324") == "一教324"
        assert normalize_room_name("二教201") == "二教201"
        assert normalize_room_name("润杨体育馆") == "润杨体育馆"

    def test_alphanumeric_suffix_preserved(self):
        assert normalize_room_name("三教A201") == "智华楼A201"
        assert normalize_room_name("智华A201") == "智华楼A201"

    def test_whitespace_stripped(self):
        assert normalize_room_name("  三教102  ") == "智华楼102"

    def test_aliases_dict_includes_self_alias(self):
        """The canonical name must be a self-alias so longest-prefix-first
        iteration picks it before the shorter alias (e.g. 智华楼 before 智华).
        """
        assert "智华楼" in BUILDING_ALIASES
        assert BUILDING_ALIASES["智华楼"] == "智华楼"
        # And 三教 → 智华楼
        assert BUILDING_ALIASES["三教"] == "智华楼"
        assert BUILDING_ALIASES["智华"] == "智华楼"



# -- Mark for live tests (skipped by default) --------------------------------


class TestFirstFullWeekStart:
    """Round semester_start UP to the next Monday.

    TIS week 1 begins on the first FULL Mon-Sun week that follows the
    first class day. If classes start on a Tuesday (e.g. Tue Feb 24),
    TIS week 1 starts the NEXT Monday (Mar 2), not the preceding one.
    The days Tue-Sun between them are "week 0" / pre-class.
    """

    def test_tuesday_rounds_forward(self):
        import datetime as dt
        # Spring 2026: classes officially start Tue Feb 24, 2026
        # TIS week 1 = Mon Mar 2 - Sun Mar 8 (the first full Mon-Sun week
        # after the start date)
        assert _first_full_week_start(dt.date(2026, 2, 24)) == dt.date(2026, 3, 2)

    def test_monday_unchanged(self):
        import datetime as dt
        # Fall 2025: Sep 1, 2025 was a Monday → that's week 1 anchor
        assert _first_full_week_start(dt.date(2025, 9, 1)) == dt.date(2025, 9, 1)

    def test_friday_rounds_forward(self):
        import datetime as dt
        # Friday Aug 28 → next Monday Aug 31 (3 days later)
        assert _first_full_week_start(dt.date(2026, 8, 28)) == dt.date(2026, 8, 31)

    def test_sunday_rounds_forward_to_next_monday(self):
        import datetime as dt
        # Sunday Sep 6 → next Monday Sep 7
        assert _first_full_week_start(dt.date(2026, 9, 6)) == dt.date(2026, 9, 7)


class TestCurrentWeek:
    """The core inference: today → (xn, xq) → week number.

    Verified 2026-06-28 by YJ-123 borrowings distribution:
      - Today (Jun 28, Sunday) = week 17 of Spring 2026.
      - TIS week 1 starts Mon Mar 2 (the next Monday after Feb 24).
      - Borrowings span weeks 1-17 with no week 0.
    """

    ACAL = {
        "2026 Spring": {
            "semester_start": "2026-02-24",
            "spring_break": ("2026-04-04", "2026-04-12"),
            "semester_end": "2026-06-28",
            "summer_start": "2026-06-29",
        },
        "2025 Fall": {
            "semester_start": "2025-09-01",
            "spring_break": None,
            "semester_end": "2025-12-28",
            "summer_start": "2025-12-29",
        },
    }

    def test_today_spring_2026_is_week_17(self):
        """Today is 2026-06-28 (Sunday). With the round-UP rule,
        Spring 2026 (Feb 24 start) is in week 17.
        Anchor = Mon Mar 2; days = 118; 118//7 + 1 = 17.
        """
        import datetime as dt
        w = current_week("2025-2026", "2", today=dt.date(2026, 6, 28), acal=self.ACAL)
        assert w == 17

    def test_partial_first_week_counts_as_week_1(self):
        """Tue Feb 24 (first class day) is week 1, even though it's before
        the anchor Mon Mar 2. Same for the rest of the partial first week
        (Wed Feb 25 through Sun Mar 1).
        """
        import datetime as dt
        for d in [dt.date(2026, 2, 24), dt.date(2026, 2, 25), dt.date(2026, 2, 28),
                  dt.date(2026, 3, 1)]:
            w = current_week("2025-2026", "2", today=d, acal=self.ACAL)
            assert w == 1, f"{d} should be week 1, got {w}"

    def test_first_full_monday_is_week_1(self):
        """Mon Mar 2 (the first full Monday-Sunday week) is the start of week 1."""
        import datetime as dt
        w = current_week("2025-2026", "2", today=dt.date(2026, 3, 2), acal=self.ACAL)
        assert w == 1

    def test_spring_break_does_not_bump_week(self):
        """During Qingming break (Apr 4-12, 2026), `classroom now` should
        snap to the week containing the START of the break.

        Anchor = Mar 2. Apr 4 (Sat) days = 33; week = 33//7 + 1 = 5.
        So both Apr 4 and Apr 12 should return week 5.
        """
        import datetime as dt
        w_start = current_week("2025-2026", "2", today=dt.date(2026, 4, 4), acal=self.ACAL)
        w_end = current_week("2025-2026", "2", today=dt.date(2026, 4, 12), acal=self.ACAL)
        assert w_start == 5
        assert w_end == 5

    def test_outside_semester_returns_none(self):
        """Days before/after the semester window return None."""
        import datetime as dt
        # Before Spring 2026 (e.g. Feb 23, the day before classes start)
        assert current_week("2025-2026", "2", today=dt.date(2026, 2, 23), acal=self.ACAL) is None
        # After Spring 2026 (e.g. Jun 29, first day of summer)
        assert current_week("2025-2026", "2", today=dt.date(2026, 6, 29), acal=self.ACAL) is None

    def test_unknown_semester_returns_none(self):
        import datetime as dt
        # 2024-2025 xq=1 is Fall 2024, not in ACAL
        assert current_week("2024-2025", "1", today=dt.date(2024, 10, 1), acal=self.ACAL) is None

    def test_fall_semester_first_day(self):
        """Fall 2025 starts Mon Sep 1, 2025 — straightforward (anchor = start)."""
        import datetime as dt
        w = current_week("2025-2026", "1", today=dt.date(2025, 9, 1), acal=self.ACAL)
        assert w == 1
        w = current_week("2025-2026", "1", today=dt.date(2025, 9, 7), acal=self.ACAL)
        assert w == 1  # Still week 1 (Sep 1-7)
        w = current_week("2025-2026", "1", today=dt.date(2025, 9, 8), acal=self.ACAL)
        assert w == 2

    def test_week_midpoint(self):
        """Spot-check: 2026-04-15 (Wed, week 6 of Spring 2026).

        Anchor Mar 2. Apr 15 days = 44; 44 // 7 + 1 = 7. Wait —
        Mar has 31 days, so Mar 2 to Mar 31 = 29 days. Apr 1-15 = 15.
        Total = 29 + 15 = 44. 44 // 7 + 1 = 7.

        But Apr 4-12 is spring break, so Apr 15 (Wed) is AFTER the break
        and should be in week 7 (the week that starts Apr 13, Mon).
        """
        import datetime as dt
        w = current_week("2025-2026", "2", today=dt.date(2026, 4, 15), acal=self.ACAL)
        assert w == 7


@pytest.mark.live
class TestLiveOccupancyClientLive:
    """Live-server tests. Run with: pytest -m live src/test/test_live.py"""

    def test_query_room_live(self):
        """Hit the live TIS server. Requires valid CAS credentials."""
        client = LiveOccupancyClient()
        entries = client.query_room("YJ-123", xn="2025-2026", xq="2")
        # Should have at least 50 entries (real room with activity)
        assert len(entries) > 50
        # At least some borrowings
        assert sum(1 for e in entries if e.is_borrowing) > 0

    def test_current_semester_live(self):
        client = LiveOccupancyClient()
        sess = client._ensure_session()
        sem = current_semester(sess)
        # Compare against the package's own clock-derived term: a hardcoded
        # year here rots the moment the semester rolls over (it asserted
        # 2025-2026 Spring until the 2026 fall term went live).
        live = Semester.current()
        assert sem.xn == live.xn
        assert sem.xq == live.xq


if __name__ == "__main__":
    pytest.main([__file__, "-v"])