# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""SECURE counterpart: product search, parameterized, lab database.

Same lab_products table, same is_hidden filter, as vulnerable/search.py --
the only difference is that the search term is bound as a parameter instead
of being concatenated, so SQL metacharacters are inert data.
"""
from database import get_lab_db
from security_log import log_test
from vulnerable.search import _SELECT


def search(q):
    db = get_lab_db()
    query = _SELECT + "WHERE lp.name LIKE ? ESCAPE '\\' AND lp.is_hidden = 0"
    like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    try:
        rows = db.execute(query, (like,)).fetchall()
    finally:
        db.close()
    log_test("SQL Injection - Search", "/products", "secure", "no_match" if not rows else "success")
    return rows, (query, (like,))
