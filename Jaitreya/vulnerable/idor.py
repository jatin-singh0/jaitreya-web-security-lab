# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""INTENTIONALLY VULNERABLE: Insecure Direct Object Reference (IDOR).

Root cause: the order-detail page looks an order up by the id in the URL
but never checks that the logged-in user actually owns that order, so any
logged-in dummy account can read any other dummy account's order (e.g.
jatin logged in, browsing /orders/<nandini's order id>).

Scope: the main database's `orders`/`order_items` tables, but only ever
between the seeded dummy customer accounts (jatin/nandini) -- there is no real
customer data on this site at all.
"""
from security_log import log_test


def authorize(order, viewer):
    log_test("IDOR - Order Detail", "/orders/<id>", "vulnerable", "bypass")
    return True  # no ownership check at all
