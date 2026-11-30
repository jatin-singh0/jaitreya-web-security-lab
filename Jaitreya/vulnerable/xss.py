# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""INTENTIONALLY VULNERABLE: Reflected/Stored XSS.

Root cause: user-controlled text (a search term, or a review comment) is
rendered straight into the HTML page without escaping, so HTML/script tags
in the input are parsed as markup by the browser instead of shown as text.
Demo payload: <script>alert('XSS')</script>  or  <img src=x onerror=alert(1)>
"""
from markupsafe import Markup

from security_log import log_test


def render(text, category, route):
    log_test(category, route, "vulnerable", "unescaped")
    return Markup(text)
