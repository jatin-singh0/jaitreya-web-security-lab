# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Minimal, dependency-free CSRF protection (no Flask-WTF required).

Every session gets one random token (csrf_token(), exposed to Jinja as a
global). State-changing POST routes call validate_csrf() or are wrapped in
@csrf_protect. One route -- the review-submission form -- is the designated
CSRF teaching surface and skips this check while SECURITY_MODE=vulnerable;
every other protected route enforces it in both modes.
"""
import secrets
from functools import wraps

from flask import abort, request, session


def csrf_token():
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_hex(24)
        session["_csrf_token"] = token
    return token


def validate_csrf(submitted):
    expected = session.get("_csrf_token")
    return bool(expected) and bool(submitted) and secrets.compare_digest(expected, submitted)


def csrf_protect(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if request.method == "POST" and not validate_csrf(request.form.get("csrf_token", "")):
            abort(400, description="Missing or invalid CSRF token.")
        return view(*args, **kwargs)
    return wrapper
