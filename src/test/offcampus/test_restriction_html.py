"""Reported PMS restriction shape and real auth-path regression (issue40)."""

from pathlib import Path
from unittest.mock import Mock

import pytest
from requests import Response
from sustech_survival.sso._offcampus import looks_off_campus, off_campus_hint

HTML = (Path(__file__).parent / "fixtures/pms_restriction.html").read_text(encoding="utf-8")


def response(status=200, body=HTML, content_type="text/html; charset=utf-8"):
    r = Response()
    r.status_code = status
    r._content = body.encode("utf-8")
    r.encoding = "utf-8"
    r.headers["Content-Type"] = content_type
    return r


@pytest.mark.parametrize("status", [200, 403])
def test_restriction_html_accepted_by_all_booking_detectors(status):
    from sustech_survival.sso.authlib.booking import _looks_off_campus as ehall
    from sustech_survival.lib.booking.auth import _looks_off_campus as library
    from sustech_survival.lib.booking.auth import OFF_CAMPUS_HINT

    for detector in (looks_off_campus, ehall, library):
        assert detector(response(status))
    assert "not required" in OFF_CAMPUS_HINT


@pytest.mark.parametrize(
    "status,body,kind",
    [
        (200, '{"message":"仅限校内访问"}', "application/json"),
        (200, "<html><title>PMS login</title><body>Sign in</body></html>", "text/html"),
        (403, "<html><h1>Permission denied</h1></html>", "text/html"),
        (500, HTML, "text/html"),
        (200, '<html><script>var message="仅限校内访问";</script></html>', "text/html"),
    ],
)
def test_ordinary_and_json_errors_not_misclassified(status, body, kind):
    assert not looks_off_campus(response(status, body, kind))


def test_pms_auth_reports_restriction_before_json_or_cas(tmp_path, monkeypatch):
    from sustech_survival.sso.authlib.pms import PMSAuth
    from sustech_survival.sso import AuthorizerError

    r = response()

    def no_json():
        raise AssertionError("Restriction HTML must not be parsed as JSON")

    monkeypatch.setattr(r, "json", no_json)
    session = Mock()
    session.get.return_value = r
    auth = PMSAuth(skill_dir=tmp_path)
    monkeypatch.setattr(auth, "_build_cas_session", lambda: session)
    with pytest.raises(AuthorizerError, match="campus"):
        auth._get_ticket_cookies("fixture-user", "fixture-password")
    assert session.get.call_count == 1
    session.post.assert_not_called()
    assert "403" not in off_campus_hint("PMS")
