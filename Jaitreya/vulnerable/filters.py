# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""INTENTIONALLY VULNERABLE: SQL Injection in category filtering.

Root cause: the category slug from the URL is concatenated directly into
the SQL string. A slug such as  x' OR '1'='1' --  makes every row match and
comments out the trailing "AND is_hidden = 0" filter.

Scope: isolated LAB database (lab_products) only.
"""
import sqlite3

from database import get_lab_db
from security_log import log_test
from vulnerable.search import _SELECT


def filter_by_category(category_slug):
    db = get_lab_db()
    # VULNERABLE: string concatenation, not parameter binding.
    query = _SELECT + f"WHERE lc.slug = '{category_slug}' AND lp.is_hidden = 0"
    try:
        rows = db.execute(query).fetchall()
        outcome = "success"
    except sqlite3.Error:
        rows, outcome = [], "query_error"
    finally:
        db.close()
    log_test("SQL Injection - Category Filter", "/products", "vulnerable", outcome)
    return rows, query
