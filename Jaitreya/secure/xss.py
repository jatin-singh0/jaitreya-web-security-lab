# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""SECURE counterpart: output encoding (HTML-escaping) before rendering."""
from markupsafe import Markup, escape

from security_log import log_test


def render(text, category, route):
    log_test(category, route, "secure", "escaped")
    return Markup(escape(text))
