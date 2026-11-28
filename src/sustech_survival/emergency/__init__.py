"""Offline campus emergency guides with explicit provenance and phone handoffs.

No network, authentication, diagnosis, automatic call or location lookup is performed.
The bundled dataset is shared with native clients; Android owns its permission/UI behavior.
"""

from __future__ import annotations

import copy
import json
import re
from importlib.resources import files
from typing import Any
from urllib.parse import urlsplit
from string import Formatter

LANGUAGES = ("en", "zh", "ru")
ASSETS = ("catalog.json", "aed-map.jpg", "first-aid-map.jpg")


def asset_bytes(name: str) -> bytes:
    """Read one allowlisted packaged asset, without using the current directory."""
    if name not in ASSETS:
        raise ValueError(f"Unknown emergency asset: {name}")
    return files("sustech_survival").joinpath("resources", "emergency", name).read_bytes()


def validate_catalog(data: dict[str, Any]) -> None:
    """Reject incomplete categories, missing translations and unsafe handoffs."""
    if data.get("schema") != 1 or data.get("license") != "CC-BY-SA-4.0":
        raise ValueError("Unsupported emergency dataset schema or license")
    groups = {}
    for key in ("sources", "contacts", "resources", "categories", "situations"):
        rows = data.get(key, [])
        identifiers = [row["id"] for row in rows]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError(f"Duplicate {key} identifiers")
        groups[key] = {row["id"]: row for row in rows}
    if not {"aid", "fire", "police", "disaster"} <= set(groups["categories"]):
        raise ValueError("Emergency categories must cover aid, fire, police and disaster")
    for key, rows in groups.items():
        for row in rows.values():
            if not re.fullmatch(r"[a-z][a-z0-9_]*", row["id"]):
                raise ValueError("Invalid emergency identifier")
            for field in ("name", "title", "summary"):
                if isinstance(row.get(field), dict) and any(
                    not row[field].get(language, "").strip() for language in LANGUAGES
                ):
                    raise ValueError(f"Missing {field} translation: {row['id']}")
            if "url" in row:
                url = urlsplit(row["url"])
                if url.scheme != "https" or not url.netloc or url.username or url.password:
                    raise ValueError("Emergency links must use HTTPS without credentials")
            if key not in ("sources", "categories"):
                if not row.get("sources") or not set(row["sources"]) <= groups["sources"].keys():
                    raise ValueError(f"Missing emergency provenance: {row['id']}")
            if key == "contacts" and not re.fullmatch(
                r"(?:\d{3}|0755\d{8}|1[3-9]\d{9})", row["phone"]
            ):
                raise ValueError("Invalid emergency phone number")
            if key == "resources" and row.get("asset") not in (None, *ASSETS[1:]):
                raise ValueError("Unknown emergency map asset")
            if key == "resources" and row.get("hidden_regions"):
                width, height = row["image_size"]
                for left, top, right, bottom in row["hidden_regions"]:
                    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
                        raise ValueError("Invalid historical map mask")
            if key == "categories" and row.get("default") not in groups["situations"]:
                raise ValueError("Missing default emergency guide")
            if key == "situations":
                if row.get("category") not in groups["categories"]:
                    raise ValueError("Missing emergency category")
                if not row.get("contacts") or not set(row["contacts"]) <= groups["contacts"].keys():
                    raise ValueError("Unknown emergency contact")
                if not set(row.get("resources", [])) <= groups["resources"].keys():
                    raise ValueError("Unknown emergency resource")
                for language in LANGUAGES:
                    steps = row.get("steps", {}).get(language, [])
                    if len(steps) != 3 or any(not step.strip() for step in steps):
                        raise ValueError(f"Expected three complete steps: {row['id']}/{language}")
    for category in groups["categories"].values():
        if groups["situations"][category["default"]]["category"] != category["id"]:
            raise ValueError("Default guide belongs to another emergency category")
    if data.get("flow_schema") == 1:
        _validate_flows(data, groups)


def _validate_flows(data: dict, groups: dict) -> None:
    """Validate the offline graph before a client can ship it."""
    targets = set()
    for row in groups["situations"].values():
        pages = row.get("flow", [])
        if not pages or len({p["id"] for p in pages}) != len(pages):
            raise ValueError("Missing or duplicate reading pages")
        targets.update(f"{row['id']}#{p['id']}" for p in pages)
    for row in groups["situations"].values():
        if not set(row.get("also_in", [])) <= groups["categories"].keys():
            raise ValueError("Unknown cross-listed category")
        if row.get("urgent") not in (None, *groups["contacts"]):
            raise ValueError("Unknown urgent call")
        for page in row["flow"]:
            for field in ("title", "body"):
                if any(not page.get(field, {}).get(lang, "").strip() for lang in ("en", "zh")):
                    raise ValueError("Missing reading-page translation")
            if page.get("call") not in (None, *groups["contacts"]):
                raise ValueError("Unknown reading-page call")
            if page.get("call") and page["call"] not in row["contacts"]:
                raise ValueError("Page call does not belong to this guide")
            calls = page.get("calls", [])
            for call in calls:
                if call.get("contact") not in row["contacts"]:
                    raise ValueError("Unknown contextual call")
                if any(not call.get("label", {}).get(lang) for lang in ("en", "zh")):
                    raise ValueError("Missing contextual call label")
            available = {page.get("call"), row.get("urgent"), *(c["contact"] for c in calls)}
            numbers = {groups["contacts"][c]["phone"] for c in available if c}
            for lang in ("en", "zh"):
                named = set(
                    re.findall(
                        r"(?<!\d)(120|119|110)(?!\d)", page["title"][lang] + page["body"][lang]
                    )
                )
                if not named <= numbers:
                    raise ValueError(
                        f"Instructed emergency call is unavailable: {row['id']}#{page['id']}"
                    )
            if not set(page.get("resources", [])) <= groups["resources"].keys():
                raise ValueError("Unknown page resource")
            for target in [
                page.get("next"),
                *(c.get("target") for c in page.get("choices", [])),
                *(c.get("target") for c in page.get("calls", [])),
            ]:
                if target is not None and target not in targets:
                    raise ValueError(f"Unknown reading transition: {target}")
            for choice in page.get("choices", []):
                if any(not choice.get("label", {}).get(lang) for lang in ("en", "zh")):
                    raise ValueError("Missing decision label")
            for observed in [page, *page.get("choices", []), *page.get("calls", [])]:
                for field in ("incident", "append_incident"):
                    if field in observed and any(
                        not observed[field].get(lang, "").strip() for lang in ("en", "zh")
                    ):
                        raise ValueError("Missing observation translation")
    if not set(data.get("coverage", {}).values()) <= groups["situations"].keys():
        raise ValueError("Unknown handbook coverage destination")
    if not set(data.get("quick_starts", [])) <= groups["situations"].keys():
        raise ValueError("Unknown quick-start destination")
    for key, translations in data.get("speech", {}).items():
        for text in translations.values():
            names = {name for _, name, _, _ in Formatter().parse(text) if name}
            if not names <= {"place", "location", "incident", "details"}:
                raise ValueError(f"Unknown speech placeholder: {key}")
    if not groups["contacts"].keys() <= data.get("speech", {}).keys():
        raise ValueError("Missing contact speech template")


def catalog() -> dict[str, Any]:
    """Return the complete portable dataset; every call owns its mutable result."""
    data = json.loads(asset_bytes("catalog.json"))
    validate_catalog(data)
    return data


def map_html(identifier: str) -> str:
    """Render an attributed original map while hiding obsolete printed phone blocks."""
    row = next((r for r in catalog()["resources"] if r["id"] == identifier), None)
    if row is None or not row.get("asset"):
        raise ValueError("Unknown emergency map")
    width, height = row["image_size"]
    masks = "".join(
        f'<div class="historical-phone-mask" style="position:absolute;left:{left/width*100:.4f}%;top:{top/height*100:.4f}%;width:{(right-left)/width*100:.4f}%;height:{(bottom-top)/height*100:.4f}%;background:white"></div>'
        for left, top, right, bottom in row.get("hidden_regions", [])
    )
    return (
        '<html><head><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=8,user-scalable=yes"></head>'
        f'<body style="margin:0"><div style="position:relative"><img alt="Historical campus emergency map" src="{row["asset"]}" style="display:block;width:100%;height:auto">{masks}</div></body></html>'
    )


def _text(value: dict[str, str], language: str) -> str:
    return value.get(language.split("-")[0].lower(), value["en"])


def guides(*, language: str = "en", category: str | None = None, query: str = "") -> list[dict]:
    """List localized guides, optionally filtered by category or case-insensitive text."""
    data = catalog()
    rows = []
    language = language.split("-")[0].lower()
    if language not in LANGUAGES:
        language = "en"
    if category is not None and category not in {row["id"] for row in data["categories"]}:
        raise ValueError(f"Unknown emergency category: {category}")
    for raw in data["situations"]:
        if (
            category is not None
            and raw["category"] != category
            and category not in raw.get("also_in", [])
        ):
            continue
        row = copy.deepcopy(raw)
        row.update(
            title=_text(raw["title"], language),
            summary=_text(raw["summary"], language),
            steps=raw["steps"][language],
        )
        for field in ("contacts", "resources"):
            row[field] = [
                copy.deepcopy(next(r for r in data[field] if r["id"] == key)) for key in raw[field]
            ]
            for item in row[field]:
                label = "name" if field == "contacts" else "title"
                item[label] = _text(item[label], language)
        row["sources"] = [copy.deepcopy(r) for r in data["sources"] if r["id"] in raw["sources"]]
        row["checked_on"] = data["checked_on"]
        if (
            not query
            or query.casefold()
            in (row["id"] + row["title"] + row["summary"] + " ".join(row["steps"])).casefold()
        ):
            rows.append(row)
    return rows


def guide(identifier: str, *, language: str = "en") -> dict:
    """Read one exact guide id; never silently return another emergency scenario."""
    for row in guides(language=language):
        if row["id"] == identifier:
            return row
    raise ValueError(f"Unknown emergency guide: {identifier}")


def reading(identifier: str, *, language: str = "en") -> dict:
    """Return localized reading pages and exact transitions, without any device actions."""
    row = guide(identifier, language=language)
    for page in row["flow"]:
        page["title"] = _text(page["title"], language)
        page["body"] = _text(page["body"], language)
        for choice in page.get("choices", []):
            choice["label"] = _text(choice["label"], language)
            for field in ("incident", "append_incident"):
                if field in choice:
                    choice[field] = _text(choice[field], language)
        for call in page.get("calls", []):
            call["label"] = _text(call["label"], language)
            for field in ("incident", "append_incident"):
                if field in call:
                    call[field] = _text(call[field], language)
        if "incident" in page:
            page["incident"] = _text(page["incident"], language)
    row["incident"] = _text(row["incident"], language)
    row["details_prompt"] = _text(row["details_prompt"], language)
    return row


def advance(
    target: str, *, previous: dict | None = None, decision: dict | None = None, language: str = "en"
) -> dict:
    """Resolve an observed reading visit. Keep prior visits to implement exact Back."""
    identifier, page_id = target.split("#", 1)
    row = reading(identifier, language=language)
    page = next((p for p in row["flow"] if p["id"] == page_id), None)
    if page is None:
        raise ValueError("Unknown reading page")
    previous = previous or {}
    decision = decision or {}
    if decision.get("target", target) != target:
        raise ValueError("Decision destination does not match")
    same = previous.get("target", "").split("#")[0] == identifier
    observed = decision.get("incident", "")
    appended = decision.get("append_incident", "")

    def joined(*parts):
        return "; ".join(filter(None, parts))

    prior_event = previous.get("event", previous.get("incident", ""))
    event = (
        prior_event
        if same or appended or (identifier == "collapse" and "#" in previous.get("target", ""))
        else row["incident"]
    )
    if appended and identifier != "collapse" and not same:
        event = joined(prior_event, appended)
    observed = observed or page.get("incident", "")
    prefix_cause = identifier == "collapse" and event != row["incident"]
    if observed:
        incident = joined(event, observed) if prefix_cause else observed
    elif appended:
        incident = joined(event, appended) if identifier == "collapse" else event
    else:
        incident = previous.get("incident", "") if same else event
    return {
        "target": target,
        "incident": incident,
        "event": event,
        "observation": observed or appended or (previous.get("observation", "") if same else event),
        "details": (
            previous.get("details", "") if same or appended or decision.get("carry_details") else ""
        ),
    }


def speech(
    identifier: str,
    contact: str,
    *,
    place: str = "",
    details: str = "",
    language: str = "en",
    page: str | None = None,
    observation: str = "",
) -> str:
    """A truthful spoken report; an unknown location remains unknown, never fake GPS/campus."""
    data = catalog()
    row = next((r for r in data["situations"] if r["id"] == identifier), None)
    if row is None:
        raise ValueError(f"Unknown emergency guide: {identifier}")
    if contact not in row["contacts"]:
        raise ValueError("Contact does not belong to this guide")
    current = next((p for p in row["flow"] if p["id"] == page), None) if page else None
    if page and current is None:
        raise ValueError("Unknown reading page")
    templates = data["speech"]
    location = (
        _text(templates["known_location"], language).format(place=place.strip())
        if place.strip()
        else _text(templates["unknown_location"], language)
    )
    return _text(templates[contact], language).format(
        location=location,
        incident=observation.strip()
        or _text((current or {}).get("incident", row["incident"]), language),
        details=details.strip() or _text(templates["unknown_details"], language),
    )
