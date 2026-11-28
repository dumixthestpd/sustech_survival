import copy
import hashlib
import json

import pytest
from click.testing import CliRunner

from sustech_survival import emergency
from sustech_survival.emergency.cli import emergency_cmd


def test_offline_categories_and_dispatch_numbers(monkeypatch):
    import socket

    def refuse(*args, **kwargs):
        raise AssertionError("Offline emergency guide attempted a network connection")

    monkeypatch.setattr(socket, "create_connection", refuse)
    data = emergency.catalog()
    assert {r["id"] for r in data["categories"]} == {"aid", "fire", "police", "disaster"}
    contacts = {r["id"]: r["phone"] for r in data["contacts"]}
    assert contacts["ambulance"] == "120"
    assert contacts["police"] == "110"
    assert contacts["fire"] == "119"
    assert emergency.guide("medical")["contacts"][0]["phone"] == "120"
    assert {r["id"] for r in emergency.guides(category="disaster")} == {"earthquake", "storm"}


@pytest.mark.parametrize("language", emergency.LANGUAGES)
def test_all_guides_have_three_steps_and_provenance(language):
    for row in emergency.guides(language=language):
        assert len(row["steps"]) == 3
        assert row["sources"] and row["contacts"]
        assert all(isinstance(step, str) for step in row["steps"])
    assert emergency.guide("collapse", language=language)["resources"][0]["asset"] == "aed-map.jpg"


def test_catalog_ownership_and_exact_lookup():
    mutated = emergency.catalog()
    mutated["contacts"].clear()
    assert emergency.catalog()["contacts"]
    assert emergency.guides(language="zh-CN", query="暴雨")[0]["id"] == "storm"
    with pytest.raises(ValueError, match="Unknown emergency guide"):
        emergency.guide("typo")
    with pytest.raises(ValueError, match="category"):
        emergency.guides(category="typo")
    with pytest.raises(ValueError, match="Unknown emergency asset"):
        emergency.asset_bytes("../credentials.json")


@pytest.mark.parametrize("mutation", ["phone", "source", "url", "steps", "category"])
def test_reject_incomplete_or_unsafe_data(mutation):
    data = copy.deepcopy(emergency.catalog())
    if mutation == "phone":
        data["contacts"][0]["phone"] = "120;123"
    elif mutation == "source":
        data["situations"][0]["sources"] = ["missing"]
    elif mutation == "url":
        data["sources"][0]["url"] = "javascript:alert(1)"
    elif mutation == "steps":
        data["situations"][0]["steps"]["zh"] = ["Incomplete"]
    else:
        data["categories"] = [r for r in data["categories"] if r["id"] != "disaster"]
    with pytest.raises(ValueError):
        emergency.validate_catalog(data)


def test_packaged_maps_match_recorded_source_bytes():
    for resource in emergency.catalog()["resources"]:
        if "asset" in resource:
            content = emergency.asset_bytes(resource["asset"])
            assert content.startswith(b"\xff\xd8")
            assert hashlib.sha256(content).hexdigest() == resource["sha256"]


def test_cli_reads_actual_steps_and_invalid_id_fails():
    runner = CliRunner()
    result = runner.invoke(emergency_cmd, ["show", "earthquake", "--language", "zh", "--json"])
    assert result.exit_code == 0, result.output
    assert "强烈震动" in json.loads(result.output)["steps"][0]
    assert runner.invoke(emergency_cmd, ["show", "invalid"]).exit_code != 0
    result = runner.invoke(emergency_cmd, ["list", "--category", "disaster", "--json"])
    assert len(json.loads(result.output)) == 2
