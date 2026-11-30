# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Isolated SANDBOX database for the vulnerable (SQL-injection demo) mode.

Why this exists
---------------
After a successful authentication bypass the tester lands on the normal
storefront, logged in (e.g. as the admin) and free to change anything:
edit products, place orders, update a profile, fill the cart ...

None of that may ever touch the real shop database.  So when the app is
started with SECURITY_MODE=vulnerable:

    database/jaitreya.db   (REAL)     -> opened READ-ONLY, only to clone it
    database/sandbox.db      (SANDBOX)  -> a fresh clone, created at start-up

and from that moment on every "main database" connection in the app
(`database.get_main_db()`) points at the sandbox clone.  A normal
`python app.py` (secure mode) never opens sandbox.db at all, so it always
shows the original, untouched data.

The /sandbox page (vulnerable mode only) proves this: it fingerprints the
real database file (SHA-256) and lists every row that was added / removed /
modified in the sandbox.
"""
import hashlib
import os
import sqlite3
import time
import urllib.request

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from auth.security import end_session
from csrf import validate_csrf
from database import get_lab_db

bp = Blueprint("sandbox", __name__)

MASKED_COLUMNS = {"password_hash"}


# ----------------------------------------------------------------- helpers
def _ro_uri(path):
    return "file:" + urllib.request.pathname2url(os.path.abspath(path)) + "?mode=ro"


def _connect_ro(path):
    return sqlite3.connect(_ro_uri(path), uri=True)


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sandbox_path_for(real_path):
    return os.path.join(os.path.dirname(os.path.abspath(real_path)), "sandbox.db")


# ----------------------------------------------------------------- lifecycle
def _clone(real, sandbox):
    """Copy the real DB into a brand-new sandbox file (SQLite backup API)."""
    for suffix in ("", "-journal", "-wal", "-shm"):
        try:
            os.remove(sandbox + suffix)
        except FileNotFoundError:
            pass
    src = _connect_ro(real)
    dst = sqlite3.connect(sandbox)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def prepare(app):
    """Called once from create_app() in vulnerable mode.

    Re-points app.config['MAIN_DB'] at the sandbox clone; the original path
    is kept in app.config['REAL_DB'] and is never opened for writing again.
    """
    real = app.config.get("REAL_DB") or app.config["MAIN_DB"]
    sandbox = app.config.get("SANDBOX_DB") or sandbox_path_for(real)
    persist = os.environ.get("SANDBOX_PERSIST", "0") == "1"
    if not (persist and os.path.exists(sandbox)):
        _clone(real, sandbox)
    app.config["REAL_DB"] = real
    app.config["SANDBOX_DB"] = sandbox
    app.config["MAIN_DB"] = sandbox
    app.config["REAL_DB_SHA256"] = file_sha256(real)
    app.config["SANDBOX_CREATED"] = time.strftime("%Y-%m-%d %H:%M:%S")


def reset(app):
    _clone(app.config["REAL_DB"], app.config["SANDBOX_DB"])
    app.config["SANDBOX_CREATED"] = time.strftime("%Y-%m-%d %H:%M:%S")


# ----------------------------------------------------------------- diffing
def _short(v, n=48):
    s = "" if v is None else str(v)
    return s if len(s) <= n else s[: n - 1] + "…"


def _row_text(cols, row):
    return ", ".join(f"{c}={_short('***' if c in MASKED_COLUMNS else v)}"
                     for c, v in zip(cols, row))


def diff(real_path, sandbox_path, sample_limit=8):
    """Row-level comparison real DB vs sandbox DB (both opened read-only)."""
    real, sbx = _connect_ro(real_path), _connect_ro(sandbox_path)
    out = []
    try:
        tables = [r[0] for r in real.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        for t in tables:
            cols = [c[1] for c in real.execute(f'PRAGMA table_info("{t}")')]
            a = {r[0]: r[1:] for r in real.execute(f'SELECT rowid, * FROM "{t}"')}
            try:
                b = {r[0]: r[1:] for r in sbx.execute(f'SELECT rowid, * FROM "{t}"')}
            except sqlite3.Error:
                b = {}
            added = [k for k in b if k not in a]
            removed = [k for k in a if k not in b]
            modified = [k for k in a if k in b and a[k] != b[k]]
            samples = []
            for k in added[:sample_limit]:
                samples.append(("added", k, _row_text(cols, b[k])))
            for k in removed[:sample_limit]:
                samples.append(("removed", k, _row_text(cols, a[k])))
            for k in modified[:sample_limit]:
                changes = [f"{c}: {_short('***' if c in MASKED_COLUMNS else x)} → "
                           f"{_short('***' if c in MASKED_COLUMNS else y)}"
                           for c, x, y in zip(cols, a[k], b[k]) if x != y]
                samples.append(("modified", k, "; ".join(changes)))
            out.append({"table": t, "real_count": len(a), "sandbox_count": len(b),
                        "added": len(added), "removed": len(removed),
                        "modified": len(modified), "samples": samples})
    finally:
        real.close()
        sbx.close()
    return out


# ----------------------------------------------------------------- routes
@bp.before_request
def _only_in_vulnerable_mode():
    if current_app.config["SECURITY_MODE"] != "vulnerable":
        abort(404)


@bp.route("/sandbox")
def overview():
    cfg = current_app.config
    real_now = file_sha256(cfg["REAL_DB"])
    tables = diff(cfg["REAL_DB"], cfg["SANDBOX_DB"])
    totals = {k: sum(t[k] for t in tables) for k in ("added", "removed", "modified")}
    return render_template(
        "sandbox.html", tables=tables, totals=totals,
        real_db=os.path.basename(cfg["REAL_DB"]), sandbox_db=os.path.basename(cfg["SANDBOX_DB"]),
        real_hash=cfg["REAL_DB_SHA256"], real_hash_now=real_now,
        real_untouched=(real_now == cfg["REAL_DB_SHA256"]), created=cfg["SANDBOX_CREATED"])


@bp.post("/sandbox/reset")
def reset_route():
    if not validate_csrf(request.form.get("csrf_token", "")):
        abort(400, description="Missing or invalid CSRF token.")
    reset(current_app)
    end_session()
    flash("Sandbox reset: a fresh copy of the real database was created and you were logged out.", "success")
    return redirect(url_for("shop.index"))


# ----------------------------------------------------------------- hidden page #2
@bp.route("/lab-logs")
def lab_logs():
    """Hidden page (vulnerable mode only, no link anywhere in the UI):
    a report over lab_test_logs -- which demos were triggered and how."""
    db = get_lab_db()
    try:
        summary = db.execute(
            "SELECT category, outcome, COUNT(*) AS n FROM lab_test_logs "
            "GROUP BY category, outcome ORDER BY category, outcome").fetchall()
        recent = db.execute(
            "SELECT id, category, route, mode, outcome, created_at FROM lab_test_logs "
            "ORDER BY id DESC LIMIT 100").fetchall()
        total = db.execute("SELECT COUNT(*) FROM lab_test_logs").fetchone()[0]
    finally:
        db.close()
    return render_template("lab_logs.html", summary=summary, recent=recent, total=total)
