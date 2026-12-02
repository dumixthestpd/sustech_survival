from unittest.mock import Mock

import pytest

from sustech_survival.exceptions import InvalidCredentials
from sustech_survival.sso.authorizer import AuthorizerError
from sustech_survival.sso.providers._cas_page import failure_kind
from sustech_survival.sso.providers.cas import CASAuthorizer


FORM = '<form><input name="execution" value="flow-one"></form>'


@pytest.mark.parametrize(
    "body,status,error,reason",
    [
        (FORM, 200, AuthorizerError, "did not complete"),
        (
            '<title>Login</title><script>badPassword="Invalid credentials"</script>' + FORM,
            200,
            AuthorizerError,
            "did not complete",
        ),
        (
            '<!-- Invalid credentials --><div hidden class="errors">Invalid credentials</div>'
            + FORM,
            200,
            AuthorizerError,
            "did not complete",
        ),
        (
            '<style>.errors{display:none}</style><div class="errors">Invalid credentials</div>'
            + FORM,
            200,
            AuthorizerError,
            "did not complete",
        ),
        (
            '<div style="display:none"><div style="color:red" class="errors">'
            "Invalid credentials</div></div>" + FORM,
            200,
            AuthorizerError,
            "did not complete",
        ),
        (
            '<div id="msg" class="errors">Invalid credentials.</div>' + FORM,
            200,
            InvalidCredentials,
            "rejected",
        ),
        (
            '<div class="alert-danger">用户名或密码错误</div>' + FORM,
            200,
            InvalidCredentials,
            "rejected",
        ),
        (
            '<div role="alert">操作过于频繁，请稍后再试</div>' + FORM,
            200,
            AuthorizerError,
            "rate-limiting",
        ),
        (FORM, 429, AuthorizerError, "rate-limiting"),
        (
            '<input name="captcha"><div class="errors">Invalid credentials</div>',
            200,
            AuthorizerError,
            "Interactive",
        ),
        (
            '<div class="errors">The login session has expired.</div>' + FORM,
            200,
            AuthorizerError,
            "did not complete",
        ),
    ],
)
def test_cas_post_only_explicit_visible_rejection_blames_credentials(body, status, error, reason):
    auth = CASAuthorizer.__new__(CASAuthorizer)
    auth._fetch_execution = Mock(return_value="flow-one")
    auth._login_timeout = Mock(return_value=1)
    response = Mock(status_code=status, text=body, headers={})
    session = Mock()
    session.post.return_value = response
    with pytest.raises(error, match=reason) as raised:
        auth._post_cas(session, "synthetic-user", "synthetic-password")
    assert type(raised.value) is error
    assert "script" not in str(raised.value)
    assert "flow-one" not in str(raised.value)
    assert "synthetic-password" not in str(raised.value)
    assert session.post.call_count == 1


def test_redirect_back_to_login_is_not_proof_of_wrong_password():
    auth = CASAuthorizer.__new__(CASAuthorizer)
    auth._fetch_execution = Mock(return_value="flow-one")
    auth._login_timeout = Mock(return_value=1)
    session = Mock()
    session.post.return_value = Mock(
        status_code=302, headers={"Location": "https://cas.sustech.edu.cn/cas/login"}
    )
    with pytest.raises(AuthorizerError, match="did not complete"):
        auth._post_cas(session, "synthetic-user", "synthetic-password")


@pytest.mark.parametrize(
    "html",
    [
        "<style>.errors{display:none}</style><div class=errors>Invalid credentials</div>",
        "<style>/* hidden placeholder */ div.errors, #msg { visibility: hidden !important; }</style>"
        "<div class=errors>Invalid credentials</div><div id=msg>Invalid credentials</div>",
        "<style>.placeholder { display: none; }</style>"
        "<div class=placeholder><div class=errors>Invalid credentials</div><input name=captcha></div>",
        '<div style="display:none"><div style="display:none" class=errors>Invalid credentials</div></div>',
        "<div hidden><div hidden class=errors>Invalid credentials</div></div>",
    ],
)
def test_hidden_error_placeholders_are_incomplete(html):
    assert failure_kind(html) == "incomplete"


@pytest.mark.parametrize(
    "html",
    [
        "<style>.errors{display:none}@media screen{body{color:red}}</style>"
        "<div class=errors>Invalid credentials</div>",
        "<style>.placeholder{display:none}.placeholder + .errors{display:none}</style>"
        "<div class=placeholder></div><div class=errors>Invalid credentials</div>",
    ],
    ids=["unrelated-media", "adjacent-sibling"],
)
def test_declared_css_hides_are_matched_before_dom_changes(html):
    assert failure_kind(html) == "incomplete"


def test_unknown_stylesheet_selector_does_not_hide_visible_rejection():
    assert (
        failure_kind(
            "<style>.errors:unknown { display:none }</style>"
            "<div class=errors>Invalid credentials</div>"
        )
        == "credentials"
    )
