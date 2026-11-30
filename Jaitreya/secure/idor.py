# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""SECURE counterpart: object-level authorization on the order-detail page."""
from security_log import log_test


def authorize(order, viewer):
    ok = viewer["role"] == "admin" or order["user_id"] == viewer["id"]
    log_test("IDOR - Order Detail", "/orders/<id>", "secure", "allowed" if ok else "denied")
    return ok
