"""Continuous room availability over an explicitly requested calendar interval."""
from __future__ import annotations


def interval_state(slots, begin, end):
    """Return available/occupied/closed/unknown; absent coverage never proves availability.

    Intervals are half-open. Use room_schedule(slot_minutes=1) for minute-resolution searches,
    so an adjacent reservation inside a coarser display cell does not exclude a free interval.
    """
    if end <= begin or begin.date() != end.date():
        raise ValueError("Expected an increasing interval within one calendar day")
    if slots is None:
        return "unknown"
    overlapping = sorted((s for s in slots if s.start < end and s.end > begin), key=lambda s: s.start)
    states = {getattr(s.state, "value", s.state) for s in overlapping}
    if states & {"reserved", "in_use"}:
        return "occupied"
    if "closed" in states:
        return "closed"
    if states - {"available"}:
        return "unknown"
    cursor = begin
    for slot in overlapping:
        if slot.start > cursor:
            return "unknown"
        cursor = max(cursor, slot.end)
    return "available" if cursor >= end else "unknown"
