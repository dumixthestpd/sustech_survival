# -----------------------------------------------------------------------------
# programs.py — WS Student Exchange Program search & browse
#
# REST endpoints discovered (2026-06-01):
#   GET /Main/GetSmartLeftMenuTData.do               ← JSON menu tree
#   GET /StudentExchange_2247/GetShortProjectListForStudent.do   ← paginated list
#   GET /StudentExchange_2247/GetShortProjectListCountForStudent.do ← count
#   GET /StudentExchange_2247/ProjectDetail2247.do   ← HTML detail page
# -----------------------------------------------------------------------------
from __future__ import annotations
from .. import _net

import html
import json
import re
from datetime import datetime
from typing import Any

import requests

from ..sso import WSAuth

# -- Base URL --------------------------------------------------------------------
WS_BASE = "https://ws.sustech.edu.cn"

# -- Auth singleton -------------------------------------------------------------
_AUTH: WSAuth | None = None


def _get_auth() -> WSAuth:
    global _AUTH, _token_cache
    if _AUTH is None:
        _AUTH = WSAuth()
    _AUTH.ensure()
    return _AUTH


def session() -> requests.Session:
    return _get_auth().session


_token_cache: tuple[str, str] | None = None


def user_token() -> tuple[str, str]:
    """
    Extract userToken + ts from the WS menu API.
    Both are stable for the lifetime of the session — cached after first call.
    """
    global _token_cache
    if _token_cache is not None:
        return _token_cache
    s = session()
    menu = json.loads(
        s.get(f"{WS_BASE}/Main/GetSmartLeftMenuTData.do", timeout=_net.service_timeout("ws")).text
    )
    sample = menu[0]["FunctionList"][0]["Pages"][0]["PageUrl"]
    m = re.search(r"userToken=([A-F0-9]+)", sample)
    ts_m = re.search(r"ts=(\d+)", sample)
    _token_cache = m.group(1), ts_m.group(1) if ts_m else "891"
    return _token_cache


# -- Helpers -----------------------------------------------------------------

_MS_DATE_RE = re.compile(r"\\/Date\((-?\d+)\)\\/")


def parse_ms_date(raw: str) -> str | None:
    """Parse MS JSON date /Date(ms)/ to YYYY-MM-DD string."""
    m = _MS_DATE_RE.match(raw)
    if not m:
        return None
    ms = int(m.group(1))
    if ms < 0:
        return None
    try:
        return datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d")
    except (ValueError, OSError):
        return None


def clean_str(s: str) -> str:
    """Strip HTML tags, decode entities, collapse whitespace."""
    s = re.sub(r"<[^>]+>", "", s)    # remove tags first (includes style="..." content)
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


# -- Key fields kept in list response -------------------------------------------
_PROGRAM_LIST_FIELDS = {
    "ID", "Code", "Name", "NameEn", "YearCode",
    "ProjectType", "ProjectTypeText",
    "RegionCode", "RegionName",
    "ProjectSchoolName", "ProjectAgencyName", "ProjectMajor",
    "ApplyBeginDate", "ApplyEndDate",
    "ApplyBeginDateText", "ApplyEndDateText",
    "ApplyStartAndEndDateText",
    "ApplyRange", "ApplyRangeText",
    "ApplyCondition",
    "StudentExchangeProjectGradeID", "StudentExchangeProjectGradeIDText",
    "StudentExchangeProjectClassID", "StudentExchangeProjectClassIDText",
    "StudentExchangeProjectStudyTimeID", "StudentExchangeProjectStudyTimeIDText",
    "StudentExchangeProjectStatusID", "StudentExchangeProjectStatusIDText",
    "StudentExchangeOutCatagoryIDTexts",
    "IsValid", "IsValidText", "IsValidTextByEndDate",
    "IsAppliable",
    "IsContainCourse", "IsContainCourseText",
    "IsAllowedDelay", "IsAllowedFee", "IsAllowedXueFen",
    "IsHasCondition",
    "ApplyStudentCount", "LuQuStudentCount",
    "ReadCount",
    "Fee1", "Fee2", "Fee3", "Fee4", "FeeDescript",
    "ProjectDescription",
    "ContactAagenceName", "ContactorName",
    "ContactorTelphone", "ContactorEmail",
    "TokenKey", "ProjectImageUrl",
    "EnrollInfoList", "MajorInfoList", "ProjectTimeInfoList",
    "ProjectCourseDescription",
    "EnrollSchoolNameList", "EnrollRegionNameList",
}


# -- API: list programs ---------------------------------------------------------

FILTER_PATHS = {
    "StudentExchangeProjectGradeID": "Dict/DictOptionList.do?itemName=StudentExchangeProjectGradeID",
    "YearCode": "Dict/GetYearCodeNameList.do?prevNum=5&nextNum=2",
    "StudentExchangeProjectTimeID": "Dict/DictOptionList.do?itemName=StudentExchangeProjectTimeID",
    "Catagory2ID": "Dict/DictOptionList.do?itemName=StudentExchangeOutCatagoryID",
    "StudentExchangeProjectClassID": "Dict/DictOptionList.do?itemName=StudentExchangeProjectClassID",
    "AgencyCode": "SchoolProject/GetProjectAgencyCodeKey.do",
    "RegionCode": "Dict/GetRegionListHomeList_2247.do",
    "ProjectStatusID": "Dict/GetProjectStatus.do"
}


def filter_options() -> dict[str, dict[str, str]]:
    """Official search dictionaries, preserving zero-padded IDs."""
    tok, ts = user_token()
    client = session()
    options = {}
    for key, path in FILTER_PATHS.items():
        response = client.get(f"{WS_BASE}/{path}", params={"ts": ts, "userToken": tok},
                              timeout=_net.service_timeout("ws"))
        response.raise_for_status()
        options[key] = {str(row["id"]): clean_str(row["text"]) for row in response.json()
                        if row.get("id") not in (None, "") and row.get("text")}
        if not options[key]:
            raise ValueError(f"WS returned no options for {key}")
    return options


def _filters(values):
    if set(values or {}) - FILTER_PATHS.keys():
        raise ValueError("Unknown WS filter")
    return {key: str(value) for key, value in (values or {}).items() if value not in ("", None)}


def list_programs(
    *,
    page: int = 1,
    page_size: int = 10,
    year_code: str | None = None,
    region_code: str | None = None,
    project_type: int | None = None,
    grade_id: int | None = None,
    official_filters: dict[str, str] | None = None,
    keywords: str | None = None,
) -> dict[str, Any]:
    """
    Paginated program list with optional filters.

    Returns
        record_count, page, page_size, programs (list of cleaned dicts)
    """
    tok, ts = user_token()
    s = session()

    params: dict[str, Any] = {
        "pageSize": page_size,
        "currentPageIndex": page,
        "ts": ts,
        "userToken": tok,
    }
    if year_code:
        params["YearCode"] = year_code
    if region_code:
        params["RegionCode"] = region_code
    if project_type:
        params["Catagory2ID"] = project_type
    if grade_id:
        params["StudentExchangeProjectGradeID"] = grade_id
    params.update(_filters(official_filters))
    if keywords:
        params["KeyWords"] = keywords

    # WS sends an HTML exception page for a legitimate empty result.
    if page == 1 and len(params) > 4 and _count(s, params) == 0:
        return {"record_count": 0, "page": page, "page_size": page_size, "programs": []}

    r = s.get(
        f"{WS_BASE}/StudentExchange_2247/GetShortProjectListForStudent.do",
        params=params,
        timeout=_net.service_timeout("ws"),
    )
    raw = json.loads(r.text)

    programs = []
    for item in raw.get("DataList", []):
        p = {
            k: v
            for k, v in item.items()
            if k in _PROGRAM_LIST_FIELDS and v not in ("", None, [])
        }
        # Decode HTML entities in strings
        for k, v in list(p.items()):
            if isinstance(v, str):
                p[k] = clean_str(v)
        # Parse MS date fields
        for dk in (
            "ApplyBeginDate", "ApplyEndDate",
            "ProjectBeginDate", "ProjectEndDate",
            "CreatedDate", "ModifiedDate",
        ):
            if dk in p and isinstance(p[dk], str) and p[dk].startswith("/Date"):
                p[dk] = parse_ms_date(p[dk])
        # Normalise token field
        p["token"] = p.pop("TokenKey", "")
        programs.append(p)

    return {
        "record_count": raw.get("RecordCount", 0),
        "page": raw.get("CurrentPageIndex", page),
        "page_size": raw.get("PageSize", page_size),
        "programs": programs,
    }


def search_programs(query: str, page: int = 1, page_size: int = 10, *, year: str = "",
                    region: str = "", project_type: str = "", appliable_only: bool = False,
                    official_filters: dict[str, str] | None = None) -> dict[str, Any]:
    """Search the complete catalog, then paginate matching programs."""
    from .catalog import filter_catalog
    if page < 1 or page_size < 1:
        raise ValueError("page and page_size must be positive")
    catalog = catalog_programs(official_filters) if official_filters else catalog_programs()
    rows = filter_catalog(catalog, query=query, year=year, region=region,
                          project_type=project_type, appliable_only=appliable_only)
    offset = (page - 1) * page_size
    return {"record_count": len(rows), "page": page, "page_size": page_size,
            "programs": rows[offset:offset + page_size]}


def catalog_programs(official_filters: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Load all WS pages for reliable local keyword search and combined facets."""
    from .catalog import collect_pages
    return collect_pages(lambda **kw: list_programs(official_filters=official_filters, **kw))


def get_count(
    year_code: str | None = None,
    region_code: str | None = None,
    project_type: int | None = None,
    keywords: str | None = None,
    *, official_filters: dict[str, str] | None = None,
) -> int:
    """Return total count matching filters."""
    tok, ts = user_token()
    s = session()
    params: dict[str, Any] = {"ts": ts, "userToken": tok}
    if year_code:
        params["YearCode"] = year_code
    if region_code:
        params["RegionCode"] = region_code
    if project_type:
        params["Catagory2ID"] = project_type
    if keywords:
        params["KeyWords"] = keywords

    params.update(_filters(official_filters))
    return _count(s, params)


def _count(s, params):
    r = s.get(
        f"{WS_BASE}/StudentExchange_2247/GetShortProjectListCountForStudent.do",
        params=params,
        timeout=_net.service_timeout("ws"),
    )
    r.raise_for_status()
    return int(json.loads(r.text)["RecordCount"])


# -- API: program detail -------------------------------------------------------

def get_program_detail(
    id: int | str,
    code: str | None = None,
    token: str | None = None,
) -> dict[str, Any] | None:
    """
    Fetch full detail for a program ID.

    Pass ``id`` (required). ``code`` and ``token`` are auto-resolved from
    the program list if omitted (costs one extra HTTP request).

    Returns
        {"sections": {section_name: {field: value}},
         "tables": [[[cell, ...], ...], ...],
         "token": str,
         "raw_length": int}
    or None on error.
    """
    # Resolve code+token via list lookup if not supplied
    if not code or not token:
        tok, ts = user_token()
        s = session()
        list_url = f"{WS_BASE}/StudentExchange_2247/GetShortProjectListForStudent.do"
        found_code: str | None = None
        found_token: str | None = None
        for pg in range(1, 6):
            params = {
                "pageSize": 100,
                "currentPageIndex": pg,
                "ts": ts,
                "userToken": tok,
            }
            raw = json.loads(s.get(list_url, params=params, timeout=_net.service_timeout("ws")).text)
            for item in raw.get("DataList", []):
                if str(item["ID"]) == str(id):
                    found_code = item.get("Code")
                    found_token = item.get("TokenKey")
                    break
            if found_code or not raw.get("DataList"):
                break
        code = found_code or code
        token = found_token or token

    tok, ts = user_token()
    s = session()
    params: dict[str, Any] = {"ID": id, "ts": ts, "userToken": tok}
    if code:
        params["Code"] = code
    if token:
        params["token"] = token

    r = s.get(
        f"{WS_BASE}/StudentExchange_2247/ProjectDetail2247.do",
        params=params,
        timeout=_net.service_timeout("ws"),
    )
    if r.status_code != 200 or len(r.text) < 500 or "非授权访问" in r.text:
        return None

    result = parse_detail_html(r.text)
    if not result["sections"] and not result["tables"]:
        # Fallback: extract fields directly from the list item
        user_token2, ts2 = user_token()
        s2 = session()
        fallback_code, fallback_token = code, token
        if not fallback_code or not fallback_token:
            list_url = f"{WS_BASE}/StudentExchange_2247/GetShortProjectListForStudent.do"
            for pg in range(1, 4):
                params = {
                    "pageSize": 50,
                    "currentPageIndex": pg,
                    "ts": ts2,
                    "userToken": user_token2,
                }
                raw = json.loads(s2.get(list_url, params=params, timeout=_net.service_timeout("ws")).text)
                for item in raw.get("DataList", []):
                    if str(item.get("ID")) == str(id):
                        fallback_code = item.get("Code")
                        fallback_token = item.get("TokenKey")
                        break
                if fallback_code:
                    break

        if fallback_code:
            r2 = s2.get(
                f"{WS_BASE}/StudentExchange_2247/ProjectDetail2247.do",
                params={"ID": id, "Code": fallback_code, "token": fallback_token, "ts": ts2},
                timeout=_net.service_timeout("ws"),
            )
            if r2.status_code == 200 and "非授权访问" not in r2.text:
                result = parse_detail_html(r2.text)

    result["token"] = token or ""
    return result


def parse_detail_html(html: str) -> dict[str, Any]:
    """
    Parse ProjectDetail2247.do HTML response into structured sections.

    Layout pattern: each section has
        <h4 class="sub-title">Section Name</h4>
        <blockquote>
            <p class="p"><strong>Label：&nbsp;&nbsp;</strong>Value</p>
            <p class="p"><strong>Label：&nbsp;&nbsp;</strong></p>   ← value on next <p>
            <p class="p"><strong>Next Label：&nbsp;&nbsp;</strong>Value</p>
        </blockquote>

    Tooltip labels ("等N个时间") and icon spans carry raw "<...>" inside their
    attribute values, which breaks naive tag stripping and leaks attribute
    debris into parsed values — drop the whole elements first.
    """
    html = re.sub(r"<label\b[\s\S]*?</label>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<i\b[^>]*>[\s\S]*?</i>", "", html, flags=re.DOTALL | re.IGNORECASE)
    sections: dict[str, dict[str, str]] = {}

    blocks = re.split(
        r'<h4[^>]*class="sub-title"[^>]*>(.*?)</h4>\s*<blockquote',
        html, re.DOTALL
    )
    if len(blocks) > 1:
        it = iter(blocks[1:])
        for title_html, body_html in zip(it, it):
            section = re.sub(r"<[^>]+>", "", title_html).strip() or "基本信息"

            raw_pairs = re.findall(r'<p class="p">(.*?)</p>', body_html, re.DOTALL)
            pairs: dict[str, str] = {}
            pending_key: str | None = None

            for raw in raw_pairs:
                sm = re.search(r'<strong[^>]*>(.*?)</strong>', raw)
                if sm:
                    label = re.sub(r"<[^>]+>", "", sm.group(1)).strip()
                    label = re.sub(r"&[a-z]+;", "", label)  # strip &nbsp; etc.
                    label = clean_str(label).rstrip("：").strip()
                    rest = sm.string[sm.end():]
                    rest_clean = re.sub(r"<[^>]+>", "", rest).strip()
                    rest_clean = re.sub(r"&[a-z]+;", "", rest_clean)
                    rest_clean = clean_str(rest_clean)
                    if rest_clean:
                        pairs[label] = rest_clean
                    else:
                        pending_key = label
                elif pending_key:
                    val = re.sub(r"<[^>]+>", "", raw).strip()
                    val = re.sub(r"&[a-z]+;", "", val)
                    val = clean_str(val)
                    if val:
                        pairs[pending_key] = val
                    pending_key = None

            if pairs:
                sections[section] = pairs

    # Extract tables (filter out laytpl template rows)
    tables_data: list[list[list[str]]] = []
    for tbl in re.findall(r'<table[^>]*>(.*?)</table>', html, re.DOTALL):
        rows = re.findall(r'<tr[^>]*>(.*?)</tr>', tbl, re.DOTALL)
        table_rows: list[list[str]] = []
        for row in rows:
            cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)
            cells = [
                clean_str(re.sub(r"<[^>]+>", "", c).strip())
                for c in cells
            ]
            # Drop laytpl template artefacts
            cells = [c for c in cells if c and not c.startswith("{{")]
            if cells:
                table_rows.append(cells)
        if table_rows:
            tables_data.append(table_rows)

    return {"sections": sections, "tables": tables_data, "raw_length": len(html)}
