# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Registration, login, logout and account/profile management.

SECURITY_MODE=secure     : /login uses only the parameterized lookup in
                           secure/authentication.py -- injection payloads fail.
SECURITY_MODE=vulnerable : /login first runs the intentionally injectable query
                           (vulnerable/login.py) on the SANDBOX clone of the
                           database, so e.g.  admin' --  logs in as admin there.
                           Normal credentials still work via the regular path.
"""
import config
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

import cart.service as cart_service
from auth.security import current_user_id, end_session, establish_session, login_required
from csrf import csrf_protect
from database import get_main_db
from secure import authentication as secure_auth
from vulnerable import login as vulnerable_login

bp = Blueprint("auth", __name__)


def _looks_like_injection(value):
    """True when the text contains SQL metacharacters (used for the demo panel)."""
    return any(tok in (value or "") for tok in ("'", '"', "--", ";", "/*"))


def _safe_next(value):
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return None


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user_id():
        return redirect(url_for("auth.account"))
    if request.method == "POST":
        from csrf import validate_csrf
        if not validate_csrf(request.form.get("csrf_token", "")):
            flash("Your form session expired. Please try again.", "error")
            return redirect(url_for("auth.register"))
        errors, user = secure_auth.register(
            request.form.get("full_name", ""), request.form.get("email", ""),
            request.form.get("username", ""), request.form.get("password", ""),
            request.form.get("confirm", ""))
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("register.html", form=request.form), 400
        cart_service.merge_session_into_db(user["id"])
        establish_session(user)
        flash(f"Welcome to Jaitreya, {user['full_name']}!", "success")
        return redirect(url_for("shop.index"))
    return render_template("register.html", form={})


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        from csrf import validate_csrf
        if not validate_csrf(request.form.get("csrf_token", "")):
            flash("Your form session expired. Please try again.", "error")
            return redirect(url_for("auth.login"))

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"
        next_url = _safe_next(request.form.get("next"))

        vulnerable = current_app.config["SECURITY_MODE"] == "vulnerable"
        query = None

        if vulnerable:
            # Intentionally injectable login (runs on the sandbox clone only).
            vrow, query, _ = vulnerable_login.authenticate(username, password)
            if vrow:
                cart_service.merge_session_into_db(vrow["id"])
                establish_session(vrow, remember)
                session["sandbox_auth"] = {
                    "typed": username, "query": query,
                    "injected": _looks_like_injection(username),
                    "role": vrow["role"], "as_user": vrow["username"],
                }
                flash(f"Welcome back, {vrow['full_name']}!", "success")
                return redirect(next_url or url_for("shop.index"))

        row = secure_auth.authenticate(username, password)
        if row:
            cart_service.merge_session_into_db(row["id"])
            establish_session(row, remember)
            flash(f"Welcome back, {row['full_name']}!", "success")
            return redirect(next_url or url_for("shop.index"))

        if _looks_like_injection(username):
            if not vulnerable:
                _, query, _ = secure_auth.authenticate_lab(username, password)
            session["lab_demo"] = {"username": username,
                                   "mode": current_app.config["SECURITY_MODE"],
                                   "query": query, "result": None}
            if not vulnerable:
                flash("Login rejected: the input was treated as plain text, not as SQL.", "error")
                return redirect(url_for("auth.login"))
        flash("Invalid username/email or password.", "error")
        return redirect(url_for("auth.login"))

    demo = session.pop("lab_demo", None)
    return render_template("login.html", next=request.args.get("next", ""), demo=demo)


@bp.post("/logout")
def logout():
    end_session()
    flash("You have been logged out.", "success")
    return redirect(url_for("shop.index"))


@bp.route("/account")
@login_required
def account():
    db = get_main_db()
    try:
        user = db.execute("SELECT * FROM users WHERE id = ?", (current_user_id(),)).fetchone()
        order_count = db.execute("SELECT COUNT(*) FROM orders WHERE user_id = ?",
                                 (current_user_id(),)).fetchone()[0]
        wishlist_count = db.execute("SELECT COUNT(*) FROM wishlist WHERE user_id = ?",
                                    (current_user_id(),)).fetchone()[0]
    finally:
        db.close()
    return render_template("account.html", user=user, order_count=order_count,
                           wishlist_count=wishlist_count)


@bp.post("/account/profile")
@login_required
@csrf_protect
def update_profile():
    errors = secure_auth.update_profile(
        current_user_id(), request.form.get("full_name", ""), request.form.get("email", ""))
    if errors:
        for e in errors:
            flash(e, "error")
    else:
        session["full_name"] = request.form.get("full_name", "").strip()
        flash("Profile updated.", "success")
    return redirect(url_for("auth.account"))
