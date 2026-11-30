# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Logging for the controlled vulnerability demonstrations (Section 17).

Never logs plaintext passwords, secrets, session tokens or real customer
data -- the lab database only ever holds dummy accounts and sample products,
and these log rows hold nothing more than category/route/mode/outcome.
"""
from database import get_lab_db


def log_test(category, route, mode, outcome):
    db = get_lab_db()
    try:
        db.execute(
            "INSERT INTO lab_test_logs(category, route, mode, outcome) VALUES (?, ?, ?, ?)",
            (category, route, mode, outcome))
        db.commit()
    finally:
        db.close()
