# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
import os, sqlite3, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from app import create_app
import importlib.util
# database.py (module) and database/ (data folder) share a name, so load init_db by path.
_spec = importlib.util.spec_from_file_location(
    "init_db", os.path.join(config.BASE_DIR, "database", "init_db.py"))
_init = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_init)
init_main, init_lab = _init.init_main, _init.init_lab


class Phase1Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.main = os.path.join(self.tmp.name, "main.db")
        self.lab = os.path.join(self.tmp.name, "lab.db")
        init_main(self.main); init_lab(self.lab)
        self.app = create_app({"TESTING": True, "MAIN_DB": self.main, "LAB_DB": self.lab})
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def q(self, path, sql):
        c = sqlite3.connect(path); v = c.execute(sql).fetchone()[0]; c.close(); return v

    def tables(self, path):
        c = sqlite3.connect(path)
        t = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        c.close(); return t - {"sqlite_sequence"}

    def test_homepage(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Jaitreya", r.data)

    def test_seed_counts(self):
        self.assertEqual(self.q(self.main, "SELECT COUNT(*) FROM categories"), 10)
        self.assertGreaterEqual(self.q(self.main, "SELECT COUNT(*) FROM products"), 30)
        self.assertEqual(self.q(self.main, "SELECT COUNT(*) FROM users"), 3)

    def test_max_five_products_per_category(self):
        c = sqlite3.connect(self.main)
        rows = c.execute("SELECT category_id, COUNT(*) FROM products GROUP BY category_id").fetchall()
        c.close()
        self.assertEqual(len(rows), 10)
        self.assertTrue(all(n <= 5 for _cid, n in rows), rows)
        self.assertLessEqual(self.q(self.main, "SELECT COUNT(*) FROM products"), 50)

    def test_author_credit_everywhere(self):
        import authorship
        self.assertEqual(authorship.verify_attribution(config.BASE_DIR), [])
        r = self.client.get("/")
        self.assertIn(b"Jatin Singh Kushwaha", r.data)
        self.assertEqual(r.headers["X-Author"], "Jatin Singh Kushwaha")
        self.assertIn(b'name="author" content="Jatin Singh Kushwaha"', r.data)
        self.assertIn("Jatin Singh Kushwaha", self.client.get("/humans.txt").get_data(as_text=True))

    def test_attribution_check_detects_tampering(self):
        import authorship
        old = authorship.AUTHOR_NAME
        try:
            authorship.AUTHOR_NAME = "Someone Else"
            self.assertTrue(authorship.verify_attribution(config.BASE_DIR))
            with self.assertRaises(RuntimeError):
                authorship.assert_attribution(config.BASE_DIR)
        finally:
            authorship.AUTHOR_NAME = old

    def test_password_hashing(self):
        c = sqlite3.connect(self.main)
        for (h,) in c.execute("SELECT password_hash FROM users"):
            self.assertNotIn("@123", h)
            self.assertTrue(h.startswith(("scrypt:", "pbkdf2:")))
        c.close()

    def test_databases_are_separate(self):
        self.assertFalse(self.tables(self.main) & self.tables(self.lab))
        self.assertIn("lab_users", self.tables(self.lab))
        self.assertNotIn("lab_users", self.tables(self.main))

    def test_init_is_idempotent(self):
        init_main(self.main); init_lab(self.lab)
        self.assertEqual(self.q(self.main, "SELECT COUNT(*) FROM users"), 3)

    def test_vulnerable_mode_rejects_public_host(self):
        with self.assertRaises(RuntimeError):
            config.assert_safe_host("0.0.0.0", "vulnerable")
        config.assert_safe_host("127.0.0.1", "vulnerable")


if __name__ == "__main__":
    unittest.main()
