# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Two fully separate SQLite connections: main shop DB and isolated lab DB."""
import sqlite3
from flask import current_app


def _connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_main_db():
    return _connect(current_app.config["MAIN_DB"])


def get_lab_db():
    return _connect(current_app.config["LAB_DB"])
