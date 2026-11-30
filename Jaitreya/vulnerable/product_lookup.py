# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""INTENTIONALLY VULNERABLE: SQL Injection in the product-details lookup.

Root cause: the product id from the URL is concatenated directly into the
SQL string with no quotes (a numeric context), so it does not even need
a closing quote. Appending  -- comments out the trailing
"AND is_hidden = 0" filter, exposing a hidden / unlisted lab product that
the normal page never shows (e.g. visiting /product/51 normally 404s, but
/product/51%20-- returns it).

Scope: isolated LAB database (lab_products) only.
"""
import sqlite3

from database import get_lab_db
from security_log import log_test
from vulnerable.search import _SELECT


def lookup(pid_raw):
    db = get_lab_db()
    # VULNERABLE: string concatenation in a numeric context, no quoting at all.
    query = _SELECT + f"WHERE lp.id = {pid_raw} AND lp.is_hidden = 0"
    try:
        row = db.execute(query).fetchone()
        outcome = "success" if row else "no_match"
    except sqlite3.Error:
        row, outcome = None, "query_error"
    finally:
        db.close()
    log_test("SQL Injection - Product Lookup", "/product/<id>", "vulnerable", outcome)
    return row, query
