# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""INTENTIONALLY VULNERABLE: SQL Injection in the login form.

Root cause: the username is concatenated directly into the SQL string
instead of being bound as a parameter, so a username containing SQL syntax
(for example  admin' --  ) changes the meaning of the query instead of
being treated as plain data.

Scope: this only ever runs in SECURITY_MODE=vulnerable, where the whole app
works on the disposable SANDBOX clone of the database (see sandbox.py).
get_main_db() therefore points at sandbox.db, so the real shop database is
never queried or modified by this code.
"""
import hashlib
import sqlite3

from flask import current_app

from database import get_main_db
from security_log import log_test


def authenticate(username, password):
    if not current_app.config.get("REAL_DB"):  # sandbox must be active
        raise RuntimeError("Vulnerable login requires the sandbox database.")
    db = get_main_db()  # -> sandbox clone in vulnerable mode
    pw_hash = hashlib.sha256((password or "").encode()).hexdigest()
    # VULNERABLE: the username is concatenated directly into the SQL string
    # (the password is hashed first, exactly like a real app would, which is
    # precisely why this bug is easy to miss: hashing the password does
    # nothing to protect the *username* half of the query).
    query = ("SELECT * FROM users WHERE username = '" + username +
             "' AND password_hash = '" + pw_hash + "'")
    try:
        row = db.execute(query).fetchone()
    except sqlite3.Error:
        row = None
    finally:
        db.close()
    log_test("SQL Injection - Login", "/login", "vulnerable",
             "bypass" if row else "failed")
    return row, query, ()
