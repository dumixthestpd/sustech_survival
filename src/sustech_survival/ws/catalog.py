"""Complete exchange catalog reads and combined, label-based filters."""
from __future__ import annotations

import unicodedata


def collect_pages(fetch_page, *, page_size=100):
    """Collect every page; an incomplete/repeated page is an error, not an empty match."""
    if page_size < 1:
        raise ValueError("page_size must be positive")
    result, seen, page = [], set(), 1
    while True:
        reply = fetch_page(page=page, page_size=page_size)
        rows = reply["programs"]
        total = int(reply["record_count"])
        for row in rows:
            identity = str(row.get("ID", ""))
            if not identity or identity in seen:
                raise ValueError("Exchange catalog returned missing/repeated project identities")
            seen.add(identity)
            result.append(row)
        if len(result) >= total:
            return result
        if not rows:
            raise ValueError("Exchange catalog ended before its reported total")
        page += 1


def _fold(value):
    return unicodedata.normalize("NFKC", str(value or "")).casefold().strip()


def filter_catalog(rows, *, query="", year="", region="", project_type="", appliable_only=False):
    """Combine facets and all search words; application eligibility is the server's flag."""
    words = _fold(query).split()
    fields = ("Name", "NameEn", "ProjectSchoolName", "ProjectAgencyName", "RegionName", "ProjectTypeText")
    result = []
    for row in rows:
        if year and str(row.get("YearCode", "")) != str(year):
            continue
        if region and row.get("RegionName", "") != region:
            continue
        if project_type and row.get("ProjectTypeText", "") != project_type:
            continue
        try:
            eligible = int(row.get("IsAppliable", 0)) > 0
        except (TypeError, ValueError):
            eligible = False
        if appliable_only and not eligible:
            continue
        haystack = _fold(" ".join(str(row.get(key) or "") for key in fields))
        if all(word in haystack for word in words):
            result.append(row)
    return result
