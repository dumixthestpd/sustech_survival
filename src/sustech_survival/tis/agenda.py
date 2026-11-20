"""Exam placement rules shared with the mobile timetable presentation."""
from datetime import date
import re


def exam_window(row):
    """Use an explicit TIS clock range; unknown times must remain unscheduled."""
    try:
        day = date.fromisoformat(row.get("KSRQ", "")[:10])
    except (ValueError, TypeError):
        return None
    raw = row.get("KSJTSJ", "")
    if not isinstance(raw, str):
        return None
    times = re.findall(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", raw)
    if len(times) != 2:
        return None
    minutes = [int(h) * 60 + int(m) for h, m in times if int(h) < 24 and int(m) < 60]
    if len(minutes) != 2 or minutes[0] >= minutes[1]:
        return None
    return day, minutes[0], minutes[1]
