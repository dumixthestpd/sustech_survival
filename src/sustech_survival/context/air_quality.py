"""CAMS model estimates are US AQI, not Chinese station observations."""
from datetime import datetime, timezone, timedelta
import math


def model_reading(current, *, now=None):
    """Reject missing, invalid and stale observations without reducing high valid values."""
    now = now or datetime.now(timezone.utc)
    if not isinstance(current, dict) or not isinstance(current.get("time"), str):
        return None
    try:
        stamp = datetime.fromisoformat(current["time"].replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone(timedelta(hours=8)))
        age = (now - stamp).total_seconds()
        value = current.get("us_aqi")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        if not math.isfinite(value) or not 0 <= value <= 500 or not -3600 <= age <= 10800:
            return None
        return {"aqi": round(value), "pm2_5": current.get("pm2_5"),
                "pm10": current.get("pm10"), "observed_at": stamp.isoformat(),
                "scale": "US AQI", "source": "Open-Meteo / CAMS", "modeled": True}
    except (KeyError, ValueError, TypeError):
        return None
