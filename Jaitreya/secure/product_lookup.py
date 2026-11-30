# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""SECURE counterpart: product lookup, validated + parameterized, lab DB.

Input validation: the id must be a plain non-negative integer; anything
else (including every injection payload) is rejected before a query ever
runs, which is the simplest and strongest fix for this class of bug.
"""
from database import get_lab_db
from security_log import log_test
from vulnerable.search import _SELECT


def lookup(pid_raw):
    text = str(pid_raw).strip()
    if not text.isdigit():
        log_test("SQL Injection - Product Lookup", "/product/<id>", "secure", "invalid_input")
        return None, ("input rejected: not a plain integer", (pid_raw,))
    db = get_lab_db()
    query = _SELECT + "WHERE lp.id = ? AND lp.is_hidden = 0"
    try:
        row = db.execute(query, (int(text),)).fetchone()
    finally:
        db.close()
    log_test("SQL Injection - Product Lookup", "/product/<id>", "secure",
             "success" if row else "no_match")
    return row, (query, (int(text),))
