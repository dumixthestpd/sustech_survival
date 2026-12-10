import sys
from pathlib import Path

# Ensure src/ is on path
SRC = Path(__file__).parent.parent
sys.path.insert(0, str(SRC))


import json
import pytest


@pytest.fixture
def canonical_calendar(monkeypatch):
    """Frozen public 2026 payloads; never access the network in date tests."""
    from sustech_survival.calendar import AcademicCalendar, CalendarError

    root = Path(__file__).parent / "fixtures" / "calendar" / "2026"
    payloads = {
        name: json.loads((root / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("undergraduate", "graduate", "general")
    }

    def load(cls, year, level="undergraduate", **kwargs):
        if year != 2026:
            raise CalendarError(f"No calendar fixture for {year}")
        return AcademicCalendar.from_payloads(year=year, level=level, **payloads)

    monkeypatch.setattr(AcademicCalendar, "load", classmethod(load))
    return AcademicCalendar.load(2026)
