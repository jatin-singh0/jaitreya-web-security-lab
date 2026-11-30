# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Jaitreya configuration.

SECURITY_MODE (environment variable) decides which implementation the normal
shop routes use for the educational demos:
    secure      -> parameterized / escaped / authorized code (default, safe)
    vulnerable  -> intentionally unsafe code, LAB DATABASE ONLY, localhost ONLY
There is deliberately no UI switch for this: it is a developer-only setting.
"""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
MAIN_DB = os.path.join(BASE_DIR, "database", "jaitreya.db")
LAB_DB = os.path.join(BASE_DIR, "database", "lab.db")

# In vulnerable mode the app works on a throw-away CLONE of MAIN_DB (see sandbox.py).
# Set SANDBOX_PERSIST=1 to keep sandbox.db between runs instead of re-cloning.
SANDBOX_DB = os.path.join(BASE_DIR, "database", "sandbox.db")

SECURITY_MODE = os.environ.get("SECURITY_MODE", "secure").lower()
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "5000"))
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-local-key-change-me")

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
VALID_MODES = {"secure", "vulnerable"}


def assert_safe_host(host=None, mode=None):
    """Refuse to run vulnerable mode on anything except loopback."""
    host = host or HOST
    mode = mode or SECURITY_MODE
    if mode not in VALID_MODES:
        raise RuntimeError(f"SECURITY_MODE must be one of {sorted(VALID_MODES)}")
    if mode == "vulnerable" and host not in LOOPBACK_HOSTS:
        raise RuntimeError(
            "Refusing to start: vulnerable mode may only bind to localhost "
            "(127.0.0.1). Never expose this lab to a network."
        )

MAX_CONTENT_LENGTH = 4 * 1024 * 1024  # 4 MB upload cap (product images)
ALLOWED_IMAGE_EXT = {"jpg", "jpeg", "png", "webp", "svg"}
