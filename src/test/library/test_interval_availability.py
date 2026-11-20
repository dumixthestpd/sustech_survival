from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from sustech_survival.lib.booking.availability import interval_state
from sustech_survival.lib.booking.client import LibBookingClient, LibBookingError
from sustech_survival.lib.booking.schema import RoomSlot, RoomSlotState

BEGIN = datetime(2026, 11, 22, 14)
END = BEGIN + timedelta(hours=1)


def slot(begin, end, state=RoomSlotState.AVAILABLE):
    return RoomSlot(BEGIN + timedelta(minutes=begin), BEGIN + timedelta(minutes=end), state)


@pytest.mark.parametrize("slots,expected", [
    ([slot(0, 30), slot(30, 60)], "available"),
    ([slot(-30, 0, RoomSlotState.RESERVED), slot(0, 60), slot(60, 90, RoomSlotState.RESERVED)], "available"),
    ([slot(0, 30), slot(30, 60, RoomSlotState.RESERVED)], "occupied"),
    ([slot(0, 30), slot(30, 60, RoomSlotState.CLOSED)], "closed"),
    ([slot(0, 29), slot(30, 60)], "unknown"),
    ([slot(0, 30)], "unknown"), ([], "unknown"), (None, "unknown"),
])
def test_whole_interval_required_and_boundaries_are_half_open(slots, expected):
    assert interval_state(slots, BEGIN, END) == expected


def test_client_reads_target_day_at_minute_resolution_and_does_not_hide_failure():
    client = LibBookingClient.__new__(LibBookingClient)
    client.room_schedule = Mock(return_value=[slot(0, 60)])
    assert client.interval_availability(12, BEGIN, END, lab_id=4) == "available"
    client.room_schedule.assert_called_once_with(12, BEGIN.date(), lab_id=4, slot_minutes=1)
    client.room_schedule.side_effect = RuntimeError("calendar unavailable")
    with pytest.raises(RuntimeError):
        client.interval_availability(12, BEGIN, END, lab_id=4)


def test_floor_calendar_batches_rooms_and_retains_missing_windows_as_unknown():
    client = LibBookingClient.__new__(LibBookingClient)
    client._call = Mock(return_value=[
        {"devId": 12, "openTimes": [{"openStartTime": "14:00", "openEndTime": "15:00"}]},
        {"devId": 13, "openTimes": []},
    ])
    rows = client.lab_schedule(4, BEGIN.date())
    assert len(rows[12]) == 60
    assert rows[13] == []
    assert interval_state(rows[12], BEGIN, END) == "available"
    params = client._call.call_args.kwargs["params"]
    assert params["devIds"] == "" and params["labIds"] == 4
    assert params["resvDates"] == "20261122"


def test_frequency_refusal_retries_once_after_pacing(monkeypatch):
    from sustech_survival.lib.booking import client as module
    sleep = Mock()
    monkeypatch.setattr(module.time, "sleep", sleep)
    monkeypatch.setattr(module.time, "monotonic", lambda: 10.0)
    client = LibBookingClient.__new__(LibBookingClient)
    client._call = Mock(side_effect=[LibBookingError("请求频繁,请稍后重试"), []])
    assert client.lab_schedule(4, BEGIN.date()) == {}
    assert client._call.call_count == 2
    sleep.assert_called_once_with(2.0)


def test_parameter_error_is_not_retried(monkeypatch):
    from sustech_survival.lib.booking import client as module
    sleep = Mock()
    monkeypatch.setattr(module.time, "sleep", sleep)
    client = LibBookingClient.__new__(LibBookingClient)
    client._call = Mock(side_effect=LibBookingError("请求参数错误"))
    with pytest.raises(LibBookingError):
        client.lab_schedule(4, BEGIN.date())
    assert client._call.call_count == 1
    sleep.assert_not_called()


def test_calendar_timestamps_use_campus_clock_and_keep_real_dates():
    utc = datetime(2026, 11, 22, 6, 30, tzinfo=timezone.utc)
    assert LibBookingClient._reservation_time(int(utc.timestamp() * 1000), BEGIN.date()) == datetime(2026, 11, 22, 14, 30)
    assert LibBookingClient._reservation_time("2026-11-22T06:30:00Z", BEGIN.date()) == datetime(2026, 11, 22, 14, 30)
    assert LibBookingClient._reservation_time("2026-11-21T23:30:00", BEGIN.date()) == datetime(2026, 11, 21, 23, 30)
