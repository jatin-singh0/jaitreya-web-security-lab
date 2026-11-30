# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
import importlib.util, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import config
from app import create_app

_spec = importlib.util.spec_from_file_location("init_db", os.path.join(ROOT, "database", "init_db.py"))
_init = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_init)


def make_app(mode="secure"):
    """Fresh app on temporary seeded databases (never touches real DB files)."""
    tmp = tempfile.TemporaryDirectory()
    main, lab = os.path.join(tmp.name, "main.db"), os.path.join(tmp.name, "lab.db")
    _init.init_main(main); _init.init_lab(lab)
    app = create_app({"TESTING": True, "MAIN_DB": main, "LAB_DB": lab, "SECURITY_MODE": mode})
    app._tmp = tmp
    return app
