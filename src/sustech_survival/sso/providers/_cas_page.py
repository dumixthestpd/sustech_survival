"""Classify visible CAS failures without exposing returned HTML or account data."""

import re

from bs4 import BeautifulSoup
from soupsieve import SelectorSyntaxError


_HIDDEN_STYLE = re.compile(
    r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\s*(?:!important\s*)?(?:;|$)",
    re.I,
)


def failure_kind(html: str, status: int = 200) -> str:
    if status == 429:
        return "throttled"
    soup = BeautifulSoup(html, "html.parser")
    # Conservative declared CSS hides: conditional rules may also hide content.
    # No computed CSS or media evaluation; match all selectors before DOM changes.
    hidden_nodes: set[int] = set()
    for sheet in soup.select("style"):
        css = re.sub(r"/\*.*?\*/", "", sheet.get_text(), flags=re.S)
        for rule in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
            if not _HIDDEN_STYLE.search(rule[2]):
                continue
            selector = rule[1].strip()
            if not selector:
                continue
            try:
                nodes = soup.select(selector)
            except (SelectorSyntaxError, NotImplementedError):
                continue
            hidden_nodes.update(id(node) for node in nodes)
    for node in reversed(soup.find_all(True)):
        if id(node) in hidden_nodes:
            node.decompose()
    # Remove descendants first: decomposing a parent destroys descendant attrs.
    for node in reversed(
        soup.select("script, style, template, noscript, [hidden], [aria-hidden=true]")
    ):
        node.decompose()
    for node in reversed(soup.select("[style]")):
        if _HIDDEN_STYLE.search(node.get("style", "")):
            node.decompose()
    if soup.select(
        'input[name*="captcha" i], input[id*="captcha" i], .g-recaptcha, '
        '.h-captcha, iframe[src*="recaptcha"], input[name="otp"]'
    ):
        return "interactive"
    messages = " ".join(
        node.get_text(" ", strip=True)
        for node in soup.select('#msg, .errors, .alert-danger, .error-message, [role="alert"]')
    ).lower()
    if any(
        text in messages
        for text in ("验证码", "verification code", "one-time", "captcha", "二次验证")
    ):
        return "interactive"
    if any(
        text in messages
        for text in (
            "频繁",
            "频率",
            "too many",
            "rate limit",
            "temporarily locked",
            "账户锁定",
            "账号锁定",
        )
    ):
        return "throttled"
    if any(
        text in messages
        for text in (
            "invalid credentials",
            "bad credentials",
            "incorrect password",
            "invalid username or password",
            "please check your credentials",
            "用户名或密码错误",
            "用户名或密码有误",
            "用户名或密码不正确",
        )
    ):
        return "credentials"
    return "incomplete"
