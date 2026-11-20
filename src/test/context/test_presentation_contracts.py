"""Pure policy tests; no credentials, network or service imports."""
import importlib.util
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).parents[2] / "sustech_survival"

def load(path):
    spec = importlib.util.spec_from_file_location("policy", ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_aqi_not_faked_or_stale():
    read = load("context/air_quality.py").model_reading
    now = datetime(2026, 11, 21, 4, tzinfo=timezone.utc)
    assert read({"time": "2026-11-21T12:00", "us_aqi": 350}, now=now)["aqi"] == 350
    for value in (None, True, -1, 501, float("nan")):
        assert read({"time": "2026-11-21T12:00", "us_aqi": value}, now=now) is None
    assert read({"time": "2026-11-20T12:00", "us_aqi": 30}, now=now) is None
    for current in (None, {}, {"time": None}, {"time": 42}, {"time": "invalid"}):
        assert read(current, now=now) is None

def test_exams_use_exam_clock_not_class_periods():
    read = load("tis/agenda.py").exam_window
    row = {"KSRQ": "2026-11-21", "KSJTSJ": "09:00~11:00", "KSJC": 1}
    assert read(row)[1:] == (540, 660)
    for span in (None, 9, "", "25:00-26:00", "11:00-09:00"):
        assert read({**row, "KSJTSJ": span}) is None
