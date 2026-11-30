# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""INTENTIONALLY VULNERABLE: SQL Injection in product search.

Root cause: the search term is concatenated directly into the SQL string.
A term such as  x' OR '1'='1' --  turns the WHERE clause permanently true
and comments out the trailing "AND is_hidden = 0" filter, so a hidden /
unlisted lab product leaks into the results.

Scope: isolated LAB database (lab_products) only.
"""
import sqlite3

from database import get_lab_db
from security_log import log_test

_SELECT = ("SELECT lp.id, lp.name, lp.description, lp.category_id, lp.price, lp.stock, "
          "lp.is_hidden, lc.name AS category_name, lc.slug AS category_slug, "
          "CAST((lp.price * (100 - lp.discount_percent) + 50) / 100 AS INTEGER) AS final_price, "
          "lp.discount_percent AS discount_percent, lp.rating AS rating "
          "FROM lab_products lp JOIN lab_categories lc ON lc.id = lp.category_id ")


def search(q):
    db = get_lab_db()
    # VULNERABLE: string concatenation, not parameter binding.
    query = _SELECT + f"WHERE lp.name LIKE '%{q}%' AND lp.is_hidden = 0"
    try:
        rows = db.execute(query).fetchall()
        outcome = "success"
    except sqlite3.Error:
        rows, outcome = [], "query_error"
    finally:
        db.close()
    log_test("SQL Injection - Search", "/products", "vulnerable", outcome)
    return rows, query
