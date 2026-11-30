# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Session helpers and route guards for the real (always-secure) site login."""
from functools import wraps

from flask import abort, flash, redirect, request, session, url_for


def current_user_id():
    return session.get("user_id")


def current_role():
    return session.get("role")


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user_id():
            flash("Please log in to continue.", "error")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user_id():
            flash("Please log in to continue.", "error")
            return redirect(url_for("auth.login", next=request.path))
        if current_role() != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapper


def establish_session(user_row, remember=False):
    session.clear()
    session["user_id"] = user_row["id"]
    session["username"] = user_row["username"]
    session["full_name"] = user_row["full_name"]
    session["role"] = user_row["role"]
    session.permanent = bool(remember)


def end_session():
    session.clear()
