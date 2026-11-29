"""Recognize explicit campus-access restriction responses.

Some services return a legacy403 plain-text firewall rejection; PMS also serves
an HTTP200/403 HTML notice. A service is not classified by its hostname alone:
ordinary off-campus-capable booking and login responses must remain usable.
"""

from __future__ import annotations

import requests
from bs4 import BeautifulSoup

# Canonical body string. If this changes, every submodule breaks at once.
# Don't change it without a coordinated rollout across all SUSTech clients.
OFF_CAMPUS_BODY = "Access forbidden, please contact administrator."


def looks_off_campus(r: requests.Response) -> bool:
    """Match the legacy body or visible markers on the PMS restriction HTML.

    Generic403/auth responses and JSON containing the same words are not matches.
    """
    if r.status_code not in (200, 403):
        return False
    body = r.text or ""
    if r.status_code == 403 and OFF_CAMPUS_BODY in body:
        return True
    content_type = getattr(r, "headers", {}).get("Content-Type", "")
    if not isinstance(content_type, str) or "text/html" not in content_type.lower():
        return False
    document = BeautifulSoup(body, "html.parser")
    visible = document.get_text(" ", strip=True).casefold()
    title = document.title.get_text(strip=True) if document.title else ""
    return (
        "仅限校内访问" in visible
        or "available only from the campus network" in visible
        or title == "联创打印访问提示"
    )


def off_campus_hint(module: str) -> str:
    """Build the user-facing error message for an off-campus response.

    Args:
        module: short human-readable module name (e.g. ``"PMS"``,
                ``"Booking"``, ``"Faculty"``). Used as the leading word
                of the message so users know which subsystem fired.

    Returns:
        A multi-sentence hint telling the user to connect to campus
        network. Kept stable: tests assert on substrings (``"SUSTech"``,
        ``"campus"``, ``"Wi-Fi"``).
    """
    return (
        f"{module} returned a SUSTech campus-network restriction page. "
        "You are most likely NOT on the SUSTech campus network. "
        "Connect to campus Wi-Fi / wired and retry."
    )
