from unittest.mock import Mock

import pytest

from sustech_survival.ws.catalog import collect_pages, filter_catalog


def test_search_includes_later_pages_and_combines_facets():
    page1 = {"ID": 1, "Name": "Summer", "YearCode": "2026", "IsAppliable": 1}
    page2 = {"ID": 2, "Name": "Oxford Research", "ProjectSchoolName": "Oxford",
             "RegionName": "UK", "YearCode": "2027", "ProjectTypeText": "Short", "IsAppliable": 1}
    fetch = Mock(side_effect=[{"record_count": 2, "programs": [page1]},
                              {"record_count": 2, "programs": [page2]}])
    rows = collect_pages(fetch, page_size=1)
    assert filter_catalog(rows, query="ＯＸＦＯＲＤ research", year="2027", region="UK",
                          project_type="Short", appliable_only=True) == [page2]
    assert filter_catalog(rows, query="Oxford", year="2026") == []
    assert fetch.call_args_list[1].kwargs["page"] == 2


@pytest.mark.parametrize("last", [[], [{"ID": 1}]])
def test_incomplete_or_repeated_catalog_is_not_a_success(last):
    fetch = Mock(side_effect=[{"record_count": 2, "programs": [{"ID": 1}]},
                              {"record_count": 2, "programs": last}])
    with pytest.raises(ValueError):
        collect_pages(fetch, page_size=1)


def test_ineligible_and_unknown_flags_are_excluded_only_when_requested():
    rows = [{"ID": 1, "IsAppliable": 0}, {"ID": 2}, {"ID": 3, "IsAppliable": "1"}]
    assert filter_catalog(rows) == rows
    assert filter_catalog(rows, appliable_only=True) == [rows[2]]


def test_program_names_retain_decoded_entities_for_search():
    from sustech_survival.ws.programs import clean_str
    assert clean_str("<b>AT&amp;T</b>&nbsp;Summer") == "AT&T Summer"


def test_official_filters_empty_count_skips_html_list(monkeypatch):
    from sustech_survival.ws import programs as ws
    client = Mock()
    client.get.return_value.text = '{"RecordCount":0}'
    monkeypatch.setattr(ws, "session", lambda: client)
    monkeypatch.setattr(ws, "user_token", lambda: ("test", "ts"))
    assert ws.catalog_programs({"RegionCode": "0114", "ProjectStatusID": "1"}) == []
    client.get.assert_called_once()
    assert "ListCount" in client.get.call_args.args[0]
    assert client.get.call_args.kwargs["params"]["RegionCode"] == "0114"
    with pytest.raises(ValueError):
        ws.list_programs(official_filters={"userToken": "bad"})
