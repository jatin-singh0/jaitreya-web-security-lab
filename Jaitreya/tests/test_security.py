# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Proves each controlled vulnerability demonstration both ways: the
VULNERABLE implementation is actually exploitable with the documented
payload, and the SECURE counterpart rejects/neutralizes the same payload.
Every one of these operates on dummy accounts / sample lab data only.
"""
import os, re, sqlite3, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import make_app


class SecurityBase(unittest.TestCase):
    mode = "secure"

    def setUp(self):
        self.app = make_app(self.mode)
        self.c = self.app.test_client()

    def tearDown(self):
        self.app._tmp.cleanup()

    def csrf(self, path):
        html = self.c.get(path).get_data(as_text=True)
        m = re.search(r'name="csrf_token" value="([^"]+)"', html)
        return m.group(1) if m else None

    def hidden_lab_product_id(self):
        con = sqlite3.connect(self.app.config["LAB_DB"])
        return con.execute("SELECT id FROM lab_products WHERE is_hidden = 1 LIMIT 1").fetchone()[0]


# ---------------------------------------------------------------------- #
# A. SQL Injection - Login (plain usernames: admin' --, jatin' --, ...)
# ---------------------------------------------------------------------- #
class TestSqliLogin(SecurityBase):
    def post_login(self, c, username, password="whatever"):
        html = c.get("/login").get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
        return c.post("/login", data={"username": username, "password": password,
                                      "csrf_token": token}, follow_redirects=True)

    def test_vulnerable_mode_bypass_with_comment_payload(self):
        for payload, user in (("admin' --", "Site"), ("jatin' --", "Jatin")):
            app = make_app("vulnerable"); c = app.test_client()
            r = self.post_login(c, payload, "anything")
            self.assertIn("Welcome back", r.get_data(as_text=True))
            self.assertIn("Hi, " + user, r.get_data(as_text=True))
            app._tmp.cleanup()

    def test_vulnerable_mode_bypass_with_or_true_payload(self):
        app = make_app("vulnerable"); c = app.test_client()
        r = self.post_login(c, "jatin' OR '1'='1' --", "x")
        self.assertIn("Welcome back", r.get_data(as_text=True))
        app._tmp.cleanup()

    def test_secure_mode_rejects_same_payloads(self):
        for payload in ("admin' --", "jatin' OR '1'='1' --"):
            r = self.post_login(self.c, payload)
            html = r.get_data(as_text=True)
            self.assertNotIn("Welcome back", html)
            self.assertIn("treated as plain text", html)
            self.assertEqual(self.c.get("/account").status_code, 302)
            self.assertEqual(self.c.get("/admin/").status_code, 302)

    def test_correct_credentials_work_in_both_modes(self):
        for mode in ("secure", "vulnerable"):
            app = make_app(mode); c = app.test_client()
            r = self.post_login(c, "jatin", "Jatin@123")
            self.assertIn("Welcome back", r.get_data(as_text=True), mode)
            app._tmp.cleanup()

    def test_wrong_password_still_fails_in_both_modes(self):
        for mode in ("secure", "vulnerable"):
            app = make_app(mode); c = app.test_client()
            r = self.post_login(c, "jatin", "nope")
            self.assertIn("Invalid username/email or password", r.get_data(as_text=True), mode)
            app._tmp.cleanup()


# ---------------------------------------------------------------------- #
# B/C. SQL Injection - Search & Category Filter (lab_products)
# ---------------------------------------------------------------------- #
class TestSqliSearchAndFilter(SecurityBase):
    def test_vulnerable_search_leaks_hidden_product(self):
        app = make_app("vulnerable"); c = app.test_client()
        normal = c.get("/products?q=zzz_no_such_product").get_data(as_text=True)
        self.assertIn("No products found", normal)
        payload = "zzz_no_such_product' OR '1'='1' --"
        all_html = "".join(c.get("/products", query_string={"q": payload, "page": n}).get_data(as_text=True)
                           for n in (1, 2, 3, 4, 5))
        self.assertIn("51 product", all_html)  # every lab product, hidden one included, now matches
        self.assertIn("Unlisted Prototype Gadget", all_html)
        app._tmp.cleanup()

    def test_secure_search_does_not_leak_hidden_product(self):
        app = make_app("secure"); c = app.test_client()
        payload = "zzz_no_such_product' OR '1'='1' --"
        html = c.get("/products", query_string={"q": payload}).get_data(as_text=True)
        self.assertNotIn("Unlisted Prototype Gadget", html)
        self.assertIn("No products found", html)
        app._tmp.cleanup()

    def test_direct_unit_comparison_search(self):
        from vulnerable.search import search as vuln_search
        from secure.search import search as safe_search
        with self.app.app_context():
            rows, _ = vuln_search("x' OR '1'='1' --")
            self.assertTrue(any(r["name"] == "Unlisted Prototype Gadget" for r in rows))
            rows, _ = safe_search("x' OR '1'='1' --")
            self.assertFalse(any(r["name"] == "Unlisted Prototype Gadget" for r in rows))
            self.assertEqual(rows, [])

    def test_vulnerable_category_filter_leaks_hidden_product(self):
        app = make_app("vulnerable"); c = app.test_client()
        payload = "zzz' OR '1'='1' --"
        all_html = "".join(c.get("/products", query_string={"category": payload, "page": n}).get_data(as_text=True)
                           for n in (1, 2, 3, 4, 5))
        self.assertIn("Unlisted Prototype Gadget", all_html)
        app._tmp.cleanup()

    def test_secure_category_filter_rejects_payload(self):
        from secure.filters import filter_by_category
        with self.app.app_context():
            rows, _ = filter_by_category("zzz' OR '1'='1' --")
            self.assertEqual(rows, [])

    def test_vulnerable_search_handles_quote_without_crash(self):
        app = make_app("vulnerable"); c = app.test_client()
        r = c.get("/products", query_string={"q": "O'Brien"})
        self.assertEqual(r.status_code, 200)  # malformed SQL caught, no 500
        app._tmp.cleanup()

    def test_secure_mode_products_page_unaffected_by_lab_catalog(self):
        # SECURE mode's /products is the real, untouched main-catalog page.
        html = self.c.get("/products?q=Canon").get_data(as_text=True)
        self.assertIn("Canon Mirrorless EOS R50 Camera", html)
        self.assertNotIn("Unlisted Prototype Gadget", html)


# ---------------------------------------------------------------------- #
# D. SQL Injection - Product Lookup (lab_products, numeric context)
# ---------------------------------------------------------------------- #
class TestSqliProductLookup(SecurityBase):
    def test_normal_lookup_of_hidden_product_404s_in_vulnerable_mode(self):
        app = make_app("vulnerable"); c = app.test_client()
        hidden_id = sqlite3.connect(app.config["LAB_DB"]).execute(
            "SELECT id FROM lab_products WHERE is_hidden=1 LIMIT 1").fetchone()[0]
        self.assertEqual(c.get(f"/product/{hidden_id}").status_code, 404)
        app._tmp.cleanup()

    def test_comment_payload_reveals_hidden_product(self):
        app = make_app("vulnerable"); c = app.test_client()
        hidden_id = sqlite3.connect(app.config["LAB_DB"]).execute(
            "SELECT id FROM lab_products WHERE is_hidden=1 LIMIT 1").fetchone()[0]
        html = c.get(f"/product/{hidden_id} --").get_data(as_text=True)
        self.assertIn("Unlisted Prototype Gadget", html)
        app._tmp.cleanup()

    def test_secure_lookup_rejects_non_digit_payload(self):
        from secure.product_lookup import lookup
        with self.app.app_context():
            row, _ = lookup("5 --")
            self.assertIsNone(row)

    def test_secure_lookup_accepts_plain_digits(self):
        from secure.product_lookup import lookup
        with self.app.app_context():
            row, _ = lookup("1")
            self.assertIsNotNone(row)
            self.assertEqual(row["is_hidden"], 0)

    def test_secure_mode_product_detail_unaffected_by_lab_catalog(self):
        html = self.c.get("/product/1").get_data(as_text=True)
        self.assertIn("Customer reviews", html)  # the real main-catalog page


# ---------------------------------------------------------------------- #
# XSS - search title and review comments
# ---------------------------------------------------------------------- #
class TestXss(SecurityBase):
    PAYLOAD = "<script>alert('XSS')</script>"

    def test_vulnerable_mode_reflects_raw_script_in_search_title(self):
        app = make_app("vulnerable"); c = app.test_client()
        html = c.get("/products", query_string={"q": self.PAYLOAD}).get_data(as_text=True)
        self.assertIn(self.PAYLOAD, html)
        app._tmp.cleanup()

    def test_secure_mode_escapes_script_in_search_title(self):
        html = self.c.get("/products", query_string={"q": self.PAYLOAD}).get_data(as_text=True)
        self.assertNotIn(self.PAYLOAD, html)
        self.assertIn("&lt;script&gt;", html)

    def test_vulnerable_mode_reflects_raw_script_in_review(self):
        app = make_app("vulnerable"); c = app.test_client()
        con = sqlite3.connect(app.config["MAIN_DB"])
        pid = con.execute("SELECT id FROM products LIMIT 1").fetchone()[0]
        con.execute("INSERT INTO reviews(product_id,user_id,rating,comment) VALUES (?,2,5,?)",
                   (pid, self.PAYLOAD))
        con.commit()
        html = c.get(f"/product/{pid}").get_data(as_text=True)
        # vulnerable-mode product page is lab-sourced (no reviews section) OR, if the id
        # happens to exist in the lab catalog too, reviews are intentionally suppressed there;
        # exercise the rendering function directly to prove the raw-output behaviour:
        from vulnerable.xss import render
        with app.app_context():
            self.assertIn(self.PAYLOAD, str(render(self.PAYLOAD, "XSS - Product Review", "/product/<id>")))
        app._tmp.cleanup()

    def test_secure_mode_escapes_script_in_review(self):
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        pid = con.execute("SELECT id FROM products LIMIT 1").fetchone()[0]
        con.execute("INSERT INTO reviews(product_id,user_id,rating,comment) VALUES (?,2,5,?)",
                   (pid, self.PAYLOAD))
        con.commit()
        html = self.c.get(f"/product/{pid}").get_data(as_text=True)
        self.assertNotIn(self.PAYLOAD, html)
        self.assertIn("&lt;script&gt;", html)


# ---------------------------------------------------------------------- #
# IDOR - order detail ownership check
# ---------------------------------------------------------------------- #
class TestIdor(SecurityBase):
    def _seed_two_orders(self, app):
        con = sqlite3.connect(app.config["MAIN_DB"])
        alice_id, bob_id = (con.execute("SELECT id FROM users WHERE username=?", (u,)).fetchone()[0]
                            for u in ("jatin", "nandini"))
        con.execute("INSERT INTO orders(order_code,user_id,total,status,address) VALUES "
                   "('SS-JATIN',?,500,'Placed','addr-a')", (alice_id,))
        con.execute("INSERT INTO orders(order_code,user_id,total,status,address) VALUES "
                   "('SS-NANDINI',?,700,'Placed','addr-b')", (bob_id,))
        con.commit()
        return (con.execute("SELECT id FROM orders WHERE order_code='SS-JATIN'").fetchone()[0],
                con.execute("SELECT id FROM orders WHERE order_code='SS-NANDINI'").fetchone()[0])

    def login(self, c, username, password):
        html = c.get("/login").get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
        c.post("/login", data={"username": username, "password": password, "csrf_token": token})

    def test_secure_mode_blocks_cross_account_order_view(self):
        app = make_app("secure"); c = app.test_client()
        alice_order, bob_order = self._seed_two_orders(app)
        self.login(c, "jatin", "Jatin@123")
        self.assertEqual(c.get(f"/orders/{alice_order}").status_code, 200)
        self.assertEqual(c.get(f"/orders/{bob_order}").status_code, 403)
        app._tmp.cleanup()

    def test_vulnerable_mode_allows_cross_account_order_view(self):
        app = make_app("vulnerable"); c = app.test_client()
        alice_order, bob_order = self._seed_two_orders(app)
        self.login(c, "jatin", "Jatin@123")
        r = c.get(f"/orders/{bob_order}")
        self.assertEqual(r.status_code, 200)
        self.assertIn("SS-NANDINI", r.get_data(as_text=True))
        app._tmp.cleanup()

    def test_admin_can_always_view_any_order(self):
        alice_order, bob_order = self._seed_two_orders(self.app)
        self.login(self.c, "admin", "Admin@123")
        self.assertEqual(self.c.get(f"/orders/{alice_order}").status_code, 200)
        self.assertEqual(self.c.get(f"/orders/{bob_order}").status_code, 200)


# ---------------------------------------------------------------------- #
# CSRF - review submission form
# ---------------------------------------------------------------------- #
class TestCsrf(SecurityBase):
    def login(self, c, username, password):
        html = c.get("/login").get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
        c.post("/login", data={"username": username, "password": password, "csrf_token": token})

    def test_secure_mode_rejects_review_without_token(self):
        self.login(self.c, "jatin", "Jatin@123")
        r = self.c.post("/product/1/review", data={"rating": "5", "comment": "forged review"})
        self.assertEqual(r.status_code, 400)
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        self.assertIsNone(con.execute("SELECT 1 FROM reviews WHERE comment='forged review'").fetchone())

    def test_secure_mode_accepts_review_with_valid_token(self):
        self.login(self.c, "jatin", "Jatin@123")
        token = self.csrf("/product/1")
        r = self.c.post("/product/1/review", data={"rating": "5", "comment": "genuine review",
                                                    "csrf_token": token})
        self.assertEqual(r.status_code, 302)
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        self.assertIsNotNone(con.execute("SELECT 1 FROM reviews WHERE comment='genuine review'").fetchone())

    def test_vulnerable_mode_accepts_review_without_token(self):
        app = make_app("vulnerable"); c = app.test_client()
        self.login(c, "jatin", "Jatin@123")
        r = c.post("/product/1/review", data={"rating": "4", "comment": "forged but accepted"})
        self.assertEqual(r.status_code, 302)
        con = sqlite3.connect(app.config["MAIN_DB"])
        self.assertIsNotNone(con.execute("SELECT 1 FROM reviews WHERE comment='forged but accepted'").fetchone())
        app._tmp.cleanup()

    def test_review_requires_login_regardless_of_mode(self):
        for mode in ("secure", "vulnerable"):
            app = make_app(mode); c = app.test_client()
            r = c.post("/product/1/review", data={"rating": "5", "comment": "anon"})
            self.assertEqual(r.status_code, 302, mode)
            app._tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
