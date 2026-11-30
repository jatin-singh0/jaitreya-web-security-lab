# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Always-secure authentication for the real storefront (main database).

This is the login/registration logic that genuinely protects Jaitreya
accounts -- it runs the same way regardless of SECURITY_MODE, because the
SQL-Injection-in-login *demonstration* targets a separate dummy namespace
(usernames starting with "lab_", see vulnerable/login.py and
secure/authentication.py:authenticate_lab) and never this real path.
"""
import re

from werkzeug.security import check_password_hash, generate_password_hash

from database import get_main_db

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def authenticate(identifier, password):
    """Parameterized lookup by username OR email; hashed-password check."""
    identifier = (identifier or "").strip()
    db = get_main_db()
    try:
        row = db.execute(
            "SELECT * FROM users WHERE username = ? OR email = ?",
            (identifier, identifier)).fetchone()
    finally:
        db.close()
    if row and check_password_hash(row["password_hash"], password or ""):
        return row
    return None


def validate_registration(full_name, email, username, password, confirm):
    errors = []
    full_name, email, username = full_name.strip(), email.strip().lower(), username.strip()
    if len(full_name) < 2:
        errors.append("Please enter your full name.")
    if not EMAIL_RE.match(email):
        errors.append("Please enter a valid email address.")
    if not USERNAME_RE.match(username):
        errors.append("Username must be 3-30 characters: letters, numbers or underscore.")
    if len(password) < 8:
        errors.append("Password must be at least 8 characters.")
    if password != confirm:
        errors.append("Passwords do not match.")
    if errors:
        return errors, None, None, None
    return errors, full_name, email, username


def register(full_name, email, username, password, confirm):
    errors, full_name, email, username = validate_registration(
        full_name, email, username, password, confirm)
    if errors:
        return errors, None
    db = get_main_db()
    try:
        if db.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            return ["That username is already taken."], None
        if db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            return ["That email is already registered."], None
        cur = db.execute(
            "INSERT INTO users(full_name, email, username, password_hash, role) "
            "VALUES (?, ?, ?, ?, 'customer')",
            (full_name, email, username, generate_password_hash(password)))
        db.commit()
        row = db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        return [], row
    finally:
        db.close()


def update_profile(user_id, full_name, email):
    full_name, email = full_name.strip(), email.strip().lower()
    errors = []
    if len(full_name) < 2:
        errors.append("Please enter your full name.")
    if not EMAIL_RE.match(email):
        errors.append("Please enter a valid email address.")
    if errors:
        return errors
    db = get_main_db()
    try:
        clash = db.execute("SELECT 1 FROM users WHERE email = ? AND id != ?", (email, user_id)).fetchone()
        if clash:
            return ["That email is already used by another account."]
        db.execute("UPDATE users SET full_name = ?, email = ? WHERE id = ?", (full_name, email, user_id))
        db.commit()
        return []
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Secure counterpart for the "SQL Injection in Login" demonstration: shows the
# parameterized query used for an injection-looking username. The payload is
# bound as plain data, so it can never change the meaning of the query.
# ---------------------------------------------------------------------------
from security_log import log_test  # noqa: E402


def authenticate_lab(username, password):
    db = get_main_db()
    query = "SELECT * FROM users WHERE username = ?"
    try:
        row = db.execute(query, (username,)).fetchone()
    finally:
        db.close()
    ok = row is not None and check_password_hash(row["password_hash"], password or "")
    log_test("SQL Injection - Login", "/login", "secure", "rejected" if not ok else "success")
    return (row if ok else None), query, (username,)
