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
    assert {r["id"] for r in data["categories"]} == {"aid", "fire", "police", "disaster", "campus"}
    contacts = {r["id"]: r["phone"] for r in data["contacts"]}
    assert contacts["ambulance"] == "120"
    assert contacts["police"] == "110"
    assert contacts["fire"] == "119"
    assert emergency.guide("medical")["contacts"][0]["phone"] == "120"
    assert {r["id"] for r in emergency.guides(category="disaster")} == {
        "earthquake",
        "storm",
        "crowd",
    }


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


def test_map_display_hides_historical_phones_without_changing_assets():
    for identifier in ("aed", "first_aid"):
        html = emergency.map_html(identifier)
        assert "historical-phone-mask" in html and "position:absolute" in html
        assert "<script" not in html and "https:" not in html
    data = emergency.catalog()
    data["resources"][0]["hidden_regions"] = [[0, 0, 9999, 9999]]
    with pytest.raises(ValueError, match="historical map mask"):
        emergency.validate_catalog(data)


def test_cli_reads_actual_steps_and_invalid_id_fails():
    runner = CliRunner()
    result = runner.invoke(emergency_cmd, ["show", "earthquake", "--language", "zh", "--json"])
    assert result.exit_code == 0, result.output
    assert "趴下" in json.loads(result.output)["steps"][0]
    assert runner.invoke(emergency_cmd, ["show", "invalid"]).exit_code != 0
    result = runner.invoke(emergency_cmd, ["list", "--category", "disaster", "--json"])
    assert len(json.loads(result.output)) == 3
    reading = runner.invoke(emergency_cmd, ["show", "laboratory", "--reading", "-l", "en"])
    assert reading.exit_code == 0, reading.output
    assert (
        "after inhalation" in reading.output
        and "120" in reading.output
        and "laboratory#call" in reading.output
    )


def test_reading_graph_speech_and_handbook_coverage():
    data = emergency.catalog()
    assert len(data["coverage"]) == 19
    assert {"snake_bite", "snake_sighting", "dorm_fault", "elevator", "laboratory"} <= {
        r["id"] for r in data["situations"]
    }
    targets = {f"{g['id']}#{p['id']}" for g in data["situations"] for p in g["flow"]}
    for raw in data["situations"]:
        graph = emergency.reading(raw["id"], language="zh")
        for page in graph["flow"]:
            assert isinstance(page["body"], str)
            if page.get("next"):
                assert page["next"] in targets
            for decision in page.get("choices", []):
                assert decision["target"] in targets
            if contact := page.get("call"):
                text = emergency.speech(graph["id"], contact, language="zh")
                assert "具体地址" in text and "{location}" not in text
                assert "坐标" not in text and "南方科技大学" not in text
                corrected = emergency.speech(
                    graph["id"], contact, place="校外咖啡店二楼", language="zh"
                )
                assert "校外咖啡店二楼" in corrected
    collapse = emergency.reading("collapse", language="zh")["flow"][0]
    assert collapse["call"] == "ambulance"
    assert (
        next(c for c in collapse["choices"] if "判断不清" in c["label"])["target"] == "collapse#cpr"
    )
    choking = emergency.reading("choking", language="zh")["flow"][0]
    assert (
        next(c for c in choking["choices"] if "判断不清" in c["label"])["target"]
        == "choking#assist"
    )
    assert "fire" in {r["id"] for r in emergency.guides(category="campus")}


@pytest.mark.parametrize("mutation", ["transition", "role", "placeholder", "coverage"])
def test_reject_broken_reading_graph(mutation):
    data = emergency.catalog()
    if mutation == "transition":
        data["situations"][0]["flow"][0]["choices"][0]["target"] = "snake_bite#missing"
    elif mutation == "role":
        data["situations"][0]["flow"][0]["call"] = "unknown"
    elif mutation == "placeholder":
        data["speech"]["ambulance"]["zh"] += "{unknown}"
    else:
        data["coverage"]["snake_bite"] = "missing"
    with pytest.raises(ValueError):
        emergency.validate_catalog(data)


def test_observed_outcomes_and_truthful_reports():
    assert "已上岸" in emergency.speech("drowning", "ambulance", page="care", language="zh")
    assert "in the water" not in emergency.speech("drowning", "ambulance", page="care")
    assert "无法安全离开" in emergency.speech("fire", "fire", page="shelter", language="zh")
    assert "疑似" in emergency.speech("snake_bite", "ambulance", language="zh")
    assert "I have Someone" not in emergency.speech("animal_bite", "campus_medical")
    collapse = emergency.reading("collapse", language="zh")
    observed = collapse["flow"][0]["choices"][1]["incident"]
    assert "判断不清" in emergency.speech(
        "collapse", "ambulance", observation=observed, language="zh"
    )
    choking = emergency.reading("choking", language="zh")
    care = next(p for p in choking["flow"] if p["id"] == "care")
    assert not care.get("next")
    assert any(c["target"] == "choking#after" for c in care["choices"])
    assert not emergency.reading("drowning")["flow"][0].get("next")


def test_instructed_calls_and_delegation_guards():
    data = emergency.catalog()
    lab = next(g for g in data["situations"] if g["id"] == "laboratory")
    page = next(p for p in lab["flow"] if p["id"] == "call")
    assert any(c["contact"] == "ambulance" for c in page["calls"])
    page["calls"] = []
    with pytest.raises(ValueError, match="Instructed emergency call"):
        emergency.validate_catalog(data)
    support = next(p for p in emergency.reading("collapse")["flow"] if p["id"] == "support")
    assert support["call"] == "ambulance"
    assert support["calls"][0]["delegated"] is True


def test_deterioration_carries_cause_and_details_without_changing_previous():
    prior = emergency.advance("bleeding#care", language="zh")
    prior["details"] = "玻璃划伤右臂"
    decision = next(
        p for p in emergency.reading("bleeding", language="zh")["flow"] if p["id"] == "care"
    )["choices"][0]
    current = emergency.advance(
        decision["target"], previous=prior, decision=decision, language="zh"
    )
    report = emergency.speech(
        "collapse",
        "ambulance",
        observation=current["incident"],
        details=current["details"],
        language="zh",
    )
    assert "出血" in report and "呼吸" in report and "玻璃划伤右臂" in report
    assert "呼吸" not in prior["incident"]
    bite = next(
        p for p in emergency.reading("snake_sighting", language="zh")["flow"] if p["id"] == "report"
    )["calls"][0]
    assert bite["target"] == "snake_bite#safe"
    assert "疑似" in emergency.advance(bite["target"], language="zh")["incident"]


def test_two_decision_choking_keeps_cause_and_only_selected_breathing():
    check = emergency.advance("choking#check", language="zh")
    decisions = emergency.reading("choking", language="zh")["flow"][0]["choices"]
    collapse = emergency.advance(
        "collapse#check", previous=check, decision=decisions[2], language="zh"
    )
    breathing = emergency.reading("collapse", language="zh")["flow"][0]["choices"]
    cpr = emergency.advance("collapse#cpr", previous=collapse, decision=breathing[0], language="zh")
    assert "噎住" in cpr["incident"] and "喘息" in cpr["incident"]
    normal = emergency.advance(
        "collapse#breathing", previous=collapse, decision=breathing[2], language="zh"
    )
    assert "噎住" in normal["incident"] and "喘息" not in normal["incident"]
    assert "呼吸情况还需要确认" not in normal["incident"]
    deteriorated = next(
        p for p in emergency.reading("collapse", language="zh")["flow"] if p["id"] == "breathing"
    )["choices"]
    assert len(deteriorated) == 2
    assert (
        "喘息"
        in emergency.advance(
            "collapse#cpr", previous=normal, decision=deteriorated[0], language="zh"
        )["incident"]
    )
    assert (
        "判断不清"
        in emergency.advance(
            "collapse#cpr", previous=normal, decision=deteriorated[1], language="zh"
        )["incident"]
    )
    care = next(p for p in emergency.reading("choking", language="zh")["flow"] if p["id"] == "care")
    choice = care["choices"][0]
    assert "尚未评估" in choice["append_incident"] and "异常" not in choice["append_incident"]
    english = next(p for p in emergency.reading("choking")["flow"] if p["id"] == "care")["choices"][
        0
    ]
    visit = emergency.advance(
        "collapse#cpr", previous=emergency.advance("choking#care"), decision=english
    )
    assert visit["observation"] == english["append_incident"]
    assert "unresponsive" in visit["observation"] and "; " in visit["observation"]
    assert "floor/room" in emergency.reading("fire")["details_prompt"]
    assert "responsiveness" not in emergency.reading("fire")["details_prompt"]
    sight = emergency.advance("snake_sighting#report", language="zh")
    sight["details"] = "右脚，十分钟前"
    call = next(
        p for p in emergency.reading("snake_sighting", language="zh")["flow"] if p["id"] == "report"
    )["calls"][0]
    assert (
        emergency.advance(call["target"], previous=sight, decision=call, language="zh")["details"]
        == sight["details"]
    )
