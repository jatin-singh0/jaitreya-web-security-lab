# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
import os, sqlite3, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import make_app


class AuthBase(unittest.TestCase):
    mode = "secure"

    def setUp(self):
        self.app = make_app(self.mode)
        self.c = self.app.test_client()

    def tearDown(self):
        self.app._tmp.cleanup()

    def csrf(self, path="/login"):
        html = self.c.get(path).get_data(as_text=True)
        import re
        m = re.search(r'name="csrf_token" value="([^"]+)"', html)
        return m.group(1)

    def login(self, username, password, remember=False):
        data = {"username": username, "password": password, "csrf_token": self.csrf("/login")}
        if remember:
            data["remember"] = "on"
        return self.c.post("/login", data=data, follow_redirects=False)

    def register(self, **over):
        form = {"full_name": "Test User", "email": "test@example.com", "username": "testuser",
                "password": "Passw0rd1", "confirm": "Passw0rd1"}
        form.update(over)
        form["csrf_token"] = self.csrf("/register")
        return self.c.post("/register", data=form, follow_redirects=False)


class TestRegistration(AuthBase):
    def test_successful_registration_logs_in(self):
        r = self.register()
        self.assertEqual(r.status_code, 302)
        self.assertIn("Welcome to Jaitreya", self.c.get("/").get_data(as_text=True))

    def test_duplicate_username_and_email_rejected(self):
        self.assertEqual(self.register(username="jatin", email="new@example.com").status_code, 400)
        self.assertEqual(self.register(username="newname", email="jatin@jaitreya.com").status_code, 400)

    def test_password_mismatch_and_short_password_rejected(self):
        self.assertEqual(self.register(confirm="different").status_code, 400)
        self.assertEqual(self.register(password="short", confirm="short").status_code, 400)

    def test_invalid_email_and_username_rejected(self):
        self.assertEqual(self.register(email="not-an-email").status_code, 400)
        self.assertEqual(self.register(username="a b!").status_code, 400)

    def test_cannot_register_as_admin(self):
        self.register()
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        role = con.execute("SELECT role FROM users WHERE username='testuser'").fetchone()[0]
        self.assertEqual(role, "customer")

    def test_registration_requires_csrf_token(self):
        r = self.c.post("/register", data={"full_name": "X", "email": "x@x.com", "username": "xuser",
                                           "password": "Passw0rd1", "confirm": "Passw0rd1"})
        self.assertEqual(r.status_code, 302)  # redirected back to register, not registered
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        self.assertIsNone(con.execute("SELECT 1 FROM users WHERE username='xuser'").fetchone())


class TestLoginLogout(AuthBase):
    def test_valid_login_and_logout(self):
        r = self.login("jatin", "Jatin@123")
        self.assertEqual(r.status_code, 302)
        self.assertIn("Hi, Jatin", self.c.get("/").get_data(as_text=True))
        logout_token = self.csrf("/")
        r = self.c.post("/logout", data={"csrf_token": logout_token})
        self.assertIn("Login", self.c.get("/").get_data(as_text=True))

    def test_login_by_email(self):
        r = self.login("jatin@jaitreya.com", "Jatin@123")
        self.assertEqual(r.status_code, 302)

    def test_wrong_password_rejected(self):
        self.login("jatin", "wrong-password")
        self.assertIn("Invalid username", self.c.get("/login").get_data(as_text=True))

    def test_login_requires_csrf_token(self):
        r = self.c.post("/login", data={"username": "jatin", "password": "Jatin@123"})
        self.assertEqual(r.status_code, 302)
        self.assertNotIn("Hi, Jatin", self.c.get("/").get_data(as_text=True))

    def test_sql_metacharacters_in_real_login_do_not_bypass(self):
        for payload in ("admin' --", "' OR '1'='1", "jatin'--"):
            self.login(payload, "whatever")
            self.assertNotIn("Hi,", self.c.get("/").get_data(as_text=True))

    def test_account_requires_login_then_shows_profile(self):
        self.assertEqual(self.c.get("/account").status_code, 302)
        self.login("nandini", "Nandini@123")
        html = self.c.get("/account").get_data(as_text=True)
        self.assertIn("nandini", html)

    def test_profile_update(self):
        self.login("nandini", "Nandini@123")
        token = self.csrf("/account")
        r = self.c.post("/account/profile", data={"full_name": "Robert", "email": "nandini@jaitreya.com",
                                                   "csrf_token": token})
        self.assertEqual(r.status_code, 302)
        self.assertIn("Robert", self.c.get("/account").get_data(as_text=True))


class TestCartPersistenceAndWishlist(AuthBase):
    def test_guest_cart_merges_into_account_on_login(self):
        con = sqlite3.connect(self.app.config["MAIN_DB"]); con.row_factory = sqlite3.Row
        pid = con.execute("SELECT id FROM products WHERE stock > 5 LIMIT 1").fetchone()["id"]
        self.c.post("/cart/add", data={"product_id": pid}, headers={"X-Requested-With": "fetch"})
        self.login("jatin", "Jatin@123")
        self.assertIn("1", self.c.get("/cart").get_data(as_text=True))
        row = con.execute("SELECT quantity FROM cart_items WHERE product_id=?", (pid,)).fetchone()
        self.assertEqual(row["quantity"], 1)

    def test_wishlist_requires_login_then_add_move_remove(self):
        con = sqlite3.connect(self.app.config["MAIN_DB"]); con.row_factory = sqlite3.Row
        pid = con.execute("SELECT id FROM products WHERE stock > 5 LIMIT 1").fetchone()["id"]
        self.assertEqual(self.c.get("/wishlist").status_code, 302)
        self.login("jatin", "Jatin@123")
        self.c.post("/wishlist/add", data={"product_id": pid})
        html = self.c.get("/wishlist").get_data(as_text=True)
        self.assertIn("Move to cart", html)
        self.c.post("/wishlist/move", data={"product_id": pid})
        self.assertNotIn("Move to cart", self.c.get("/wishlist").get_data(as_text=True))
        self.assertIn("1", self.c.get("/cart").get_data(as_text=True))


class TestCheckoutAndOrders(AuthBase):
    def _add_and_checkout(self, qty=1):
        con = sqlite3.connect(self.app.config["MAIN_DB"]); con.row_factory = sqlite3.Row
        pid = con.execute("SELECT id FROM products WHERE stock > 5 LIMIT 1").fetchone()["id"]
        self.login("jatin", "Jatin@123")
        self.c.post("/cart/add", data={"product_id": pid, "quantity": qty}, headers={"X-Requested-With": "fetch"})
        token = self.csrf("/checkout")
        addr = {"full_name": "Jatin Singh Kushwaha", "phone": "9999999999", "address_line": "1 Demo St",
                "city": "Faridabad", "state": "HR", "pincode": "121001", "csrf_token": token}
        return self.c.post("/checkout", data=addr, follow_redirects=False), pid

    def test_checkout_creates_order_and_clears_cart_and_reduces_stock(self):
        con = sqlite3.connect(self.app.config["MAIN_DB"]); con.row_factory = sqlite3.Row
        before = con.execute("SELECT stock FROM products WHERE id=(SELECT id FROM products WHERE stock>5 LIMIT 1)").fetchone()["stock"]
        r, pid = self._add_and_checkout(qty=2)
        self.assertEqual(r.status_code, 302)
        self.assertIn("Your cart is empty", self.c.get("/cart").get_data(as_text=True))
        after = sqlite3.connect(self.app.config["MAIN_DB"]).execute(
            "SELECT stock FROM products WHERE id=?", (pid,)).fetchone()[0]
        self.assertEqual(after, before - 2)
        orders = sqlite3.connect(self.app.config["MAIN_DB"]).execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        self.assertEqual(orders, 1)

    def test_checkout_requires_login_and_nonempty_cart(self):
        r = self.c.get("/checkout")
        self.assertEqual(r.status_code, 302)
        self.login("jatin", "Jatin@123")
        self.assertEqual(self.c.get("/checkout", follow_redirects=True).status_code, 200)

    def test_checkout_missing_address_field_rejected(self):
        con = sqlite3.connect(self.app.config["MAIN_DB"]); con.row_factory = sqlite3.Row
        pid = con.execute("SELECT id FROM products WHERE stock > 5 LIMIT 1").fetchone()["id"]
        self.login("jatin", "Jatin@123")
        self.c.post("/cart/add", data={"product_id": pid}, headers={"X-Requested-With": "fetch"})
        token = self.csrf("/checkout")
        r = self.c.post("/checkout", data={"full_name": "", "csrf_token": token})
        orders = sqlite3.connect(self.app.config["MAIN_DB"]).execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        self.assertEqual(orders, 0)

    def test_order_history_and_detail_for_owner(self):
        r, pid = self._add_and_checkout()
        html = self.c.get("/orders").get_data(as_text=True)
        self.assertIn("SS-", html)
        order_id = sqlite3.connect(self.app.config["MAIN_DB"]).execute("SELECT id FROM orders").fetchone()[0]
        detail = self.c.get(f"/orders/{order_id}").get_data(as_text=True)
        self.assertIn("Delivery address", detail)

    def test_order_detail_404_for_nonexistent(self):
        self.login("jatin", "Jatin@123")
        self.assertEqual(self.c.get("/orders/99999").status_code, 404)


class TestAdminAuthorization(AuthBase):
    def test_customer_blocked_from_admin(self):
        self.login("jatin", "Jatin@123")
        for url in ("/admin/", "/admin/products", "/admin/users", "/admin/orders", "/admin/categories"):
            self.assertEqual(self.c.get(url).status_code, 403, url)

    def test_anonymous_redirected_to_login(self):
        self.assertEqual(self.c.get("/admin/").status_code, 302)

    def test_admin_can_access_dashboard_and_lists(self):
        self.login("admin", "Admin@123")
        for url in ("/admin/", "/admin/products", "/admin/users", "/admin/orders", "/admin/categories"):
            self.assertEqual(self.c.get(url).status_code, 200, url)

    def test_admin_can_add_edit_and_delete_product(self):
        self.login("admin", "Admin@123")
        con = sqlite3.connect(self.app.config["MAIN_DB"]); con.row_factory = sqlite3.Row
        cat_id = con.execute("SELECT id FROM categories LIMIT 1").fetchone()["id"]
        token = self.csrf("/admin/products/new")
        r = self.c.post("/admin/products/new", data={
            "name": "Test Gadget", "description": "desc", "category_id": cat_id, "price": "999",
            "discount_percent": "10", "stock": "5", "rating": "4.5", "section": "new",
            "csrf_token": token})
        self.assertEqual(r.status_code, 302)
        pid = sqlite3.connect(self.app.config["MAIN_DB"]).execute(
            "SELECT id FROM products WHERE name='Test Gadget'").fetchone()[0]
        token2 = self.csrf(f"/admin/products/{pid}/edit")
        r = self.c.post(f"/admin/products/{pid}/edit", data={
            "name": "Test Gadget Updated", "description": "desc", "category_id": cat_id, "price": "899",
            "discount_percent": "5", "stock": "4", "rating": "4.2", "section": "new",
            "csrf_token": token2})
        self.assertEqual(r.status_code, 302)
        self.assertIn("Test Gadget Updated", self.c.get("/admin/products").get_data(as_text=True))
        token3 = self.csrf("/admin/products")
        r = self.c.post(f"/admin/products/{pid}/delete", data={"csrf_token": token3})
        self.assertEqual(r.status_code, 302)
        self.assertIsNone(sqlite3.connect(self.app.config["MAIN_DB"]).execute(
            "SELECT 1 FROM products WHERE id=?", (pid,)).fetchone())

    def test_admin_order_status_update(self):
        self.login("admin", "Admin@123")
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        con.execute("INSERT INTO orders(order_code,user_id,total,status,address) VALUES "
                   "('SS-TEST',2,100,'Placed','x')")
        con.commit()
        order_id = con.execute("SELECT id FROM orders WHERE order_code='SS-TEST'").fetchone()[0]
        token = self.csrf("/admin/orders")
        r = self.c.post(f"/admin/orders/{order_id}/status", data={"status": "Shipped", "csrf_token": token})
        self.assertEqual(r.status_code, 302)
        status = sqlite3.connect(self.app.config["MAIN_DB"]).execute(
            "SELECT status FROM orders WHERE id=?", (order_id,)).fetchone()[0]
        self.assertEqual(status, "Shipped")

    def test_admin_category_add(self):
        self.login("admin", "Admin@123")
        token = self.csrf("/admin/categories")
        self.c.post("/admin/categories", data={"name": "Gadgets Extra", "csrf_token": token})
        self.assertIn("Gadgets Extra", self.c.get("/admin/categories").get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
