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
    if set(groups["categories"]) != {"aid", "fire", "police", "disaster"}:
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
            if key == "contacts" and not re.fullmatch(r"(?:\d{3}|0755\d{8})", row["phone"]):
                raise ValueError("Invalid emergency phone number")
            if key == "resources" and row.get("asset") not in (None, *ASSETS[1:]):
                raise ValueError("Unknown emergency map asset")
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


def catalog() -> dict[str, Any]:
    """Return the complete portable dataset; every call owns its mutable result."""
    data = json.loads(asset_bytes("catalog.json"))
    validate_catalog(data)
    return data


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
        if category is not None and raw["category"] != category:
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
