# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Vulnerable mode must work on an isolated SANDBOX clone: after the SQL-injection
login bypass the tester is signed in on the storefront, every change lands in
sandbox.db, and the real database file stays byte-for-byte identical."""
import hashlib, os, re, sqlite3, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import make_app


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


class TestSandbox(unittest.TestCase):
    def setUp(self):
        self.app = make_app("vulnerable")
        self.real = self.app.config["REAL_DB"]
        self.before = sha(self.real)
        self.c = self.app.test_client()

    def tearDown(self):
        self.app._tmp.cleanup()

    def token(self, path="/"):
        html = self.c.get(path).get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

    def bypass(self, payload="admin' --"):
        return self.c.post("/login", data={"username": payload, "password": "x",
                           "csrf_token": self.token("/login")}, follow_redirects=True)

    def test_main_db_points_to_sandbox(self):
        self.assertNotEqual(self.app.config["MAIN_DB"], self.real)
        self.assertTrue(os.path.exists(self.app.config["SANDBOX_DB"]))

    def test_bypass_lands_on_home_logged_in_as_admin(self):
        r = self.bypass()
        html = r.get_data(as_text=True)
        self.assertIn("Welcome back", html)
        self.assertNotIn("VULNERABLE MODE", html)  # site looks completely normal
        self.assertNotIn("PASSED", html)
        self.assertIn("Authentication bypass via SQL injection",
                      self.c.get("/sandbox").get_data(as_text=True))
        self.assertIn("Hi, Site", html)  # logged-in header on the home page
        self.assertEqual(self.c.get("/admin/").status_code, 200)

    def test_or_true_payload_also_logs_in(self):
        self.assertIn("Welcome back", self.bypass("jatin' OR '1'='1' --").get_data(as_text=True))

    def test_changes_go_to_sandbox_and_real_db_is_untouched(self):
        self.bypass()
        r = self.c.post("/account/profile", data={"full_name": "Hacked Admin",
                        "email": "hacked@evil.test", "csrf_token": self.token("/account")})
        self.assertEqual(r.status_code, 302)
        sb = sqlite3.connect(self.app.config["SANDBOX_DB"])
        self.assertEqual(sb.execute("SELECT full_name FROM users WHERE username='admin'").fetchone()[0], "Hacked Admin")
        real = sqlite3.connect(self.real)
        self.assertEqual(real.execute("SELECT full_name FROM users WHERE username='admin'").fetchone()[0], "Site Admin")
        self.assertEqual(sha(self.real), self.before)

    def test_sandbox_page_reports_changes_and_intact_real_db(self):
        self.bypass()
        self.c.post("/account/profile", data={"full_name": "Hacked Admin",
                    "email": "hacked@evil.test", "csrf_token": self.token("/account")})
        html = self.c.get("/sandbox").get_data(as_text=True)
        self.assertIn("Hacked Admin", html)
        self.assertIn("Intact", html)

    def test_reset_restores_fresh_copy_and_logs_out(self):
        self.bypass()
        self.c.post("/account/profile", data={"full_name": "Hacked Admin",
                    "email": "hacked@evil.test", "csrf_token": self.token("/account")})
        self.c.post("/sandbox/reset", data={"csrf_token": self.token("/")})
        sb = sqlite3.connect(self.app.config["SANDBOX_DB"])
        self.assertEqual(sb.execute("SELECT full_name FROM users WHERE username='admin'").fetchone()[0], "Site Admin")
        self.assertEqual(self.c.get("/account").status_code, 302)

    def test_wrong_lab_payload_does_not_log_in(self):
        r = self.c.post("/login", data={"username": "nobody' --", "password": "x",
                        "csrf_token": self.token("/login")}, follow_redirects=True)
        self.assertIn("Invalid username", r.get_data(as_text=True))
        self.assertEqual(self.c.get("/account").status_code, 302)


    def test_hidden_lab_logs_page_in_vulnerable_mode(self):
        self.bypass()
        r = self.c.get("/lab-logs")
        self.assertEqual(r.status_code, 200)
        self.assertIn("SQL Injection - Login", r.get_data(as_text=True))

    def test_hidden_pages_are_not_linked_from_the_ui(self):
        html = self.c.get("/").get_data(as_text=True)
        self.assertNotIn("/sandbox", html)
        self.assertNotIn("/lab-logs", html)


    def test_vulnerable_mode_product_pages_show_real_photos(self):
        # regression: detail pages in vulnerable mode used to show the category icon instead of the photo
        for pid in (1, 6, 31, 50):
            html = self.c.get(f"/product/{pid}").get_data(as_text=True)
            self.assertIn(f"/static/images/products/{pid}-", html, pid)
            self.assertNotIn("images/categories/", html.split('id="gallery-main"')[1].split(">")[0], pid)


class TestSecureModeHasNoSandbox(unittest.TestCase):
    def test_secure_mode_uses_real_db_and_hides_sandbox_page(self):
        app = make_app("secure")
        self.assertNotIn("REAL_DB", app.config)
        self.assertEqual(app.test_client().get("/sandbox").status_code, 404)
        self.assertEqual(app.test_client().get("/lab-logs").status_code, 404)
        html = app.test_client().get("/").get_data(as_text=True)
        self.assertNotIn("VULNERABLE MODE", html)
        app._tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
