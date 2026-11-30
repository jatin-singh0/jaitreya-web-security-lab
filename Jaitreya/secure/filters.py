# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""SECURE counterpart: category filtering, parameterized, lab database."""
from database import get_lab_db
from security_log import log_test
from vulnerable.search import _SELECT


def filter_by_category(category_slug):
    db = get_lab_db()
    query = _SELECT + "WHERE lc.slug = ? AND lp.is_hidden = 0"
    try:
        rows = db.execute(query, (category_slug,)).fetchall()
    finally:
        db.close()
    log_test("SQL Injection - Category Filter", "/products", "secure",
             "no_match" if not rows else "success")
    return rows, (query, (category_slug,))
