# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
import re, os, sqlite3, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import make_app


class StorefrontBase(unittest.TestCase):
    mode = "secure"

    def setUp(self):
        self.app = make_app(self.mode)
        self.c = self.app.test_client()

    def tearDown(self):
        self.app._tmp.cleanup()

    def product(self, where):
        con = sqlite3.connect(self.app.config["MAIN_DB"]); con.row_factory = sqlite3.Row
        row = con.execute(f"SELECT * FROM products WHERE {where}").fetchone(); con.close(); return row


class TestHomepage(StorefrontBase):
    def test_sections_and_branding(self):
        html = self.c.get("/").get_data(as_text=True)
        for title in ("Trending Products", "Best Sellers", "Today's Deals", "Recommended for You", "New Arrivals"):
            self.assertIn(title.replace("'", "&#39;"), html)
        self.assertIn("Shop by category", html)
        self.assertIn("Explore Products", html)
        self.assertNotIn("Security Lab", html)

    def test_products_come_from_database(self):
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        con.execute("UPDATE products SET name='Zebra Test Gadget' WHERE section='trending' AND id=(SELECT MIN(id) FROM products WHERE section='trending')")
        con.commit(); con.close()
        self.assertIn("Zebra Test Gadget", self.c.get("/").get_data(as_text=True))

    def test_all_ten_categories_linked(self):
        html = self.c.get("/").get_data(as_text=True)
        for slug in ("electronics", "mobiles", "fashion", "home-and-kitchen", "beauty",
                     "sports", "books", "accessories", "computers", "lifestyle"):
            self.assertIn(f"/products?category={slug}", html)

    def test_card_shows_price_discount_stock_and_cart_button(self):
        html = self.c.get("/").get_data(as_text=True)
        self.assertIn("% off", html); self.assertIn("★", html)
        self.assertIn("Add to Cart", html); self.assertIn("Out of stock", html)

    def test_nav_pages_load(self):
        for url in ("/about", "/contact", "/login", "/register", "/cart"):
            self.assertEqual(self.c.get(url).status_code, 200, url)
        # /account and /wishlist now require login (Phase 4/5): anonymous visitors are redirected
        for url in ("/account", "/wishlist"):
            self.assertEqual(self.c.get(url).status_code, 302, url)
        self.assertEqual(self.c.get("/nope").status_code, 404)


class TestBrowseAndSearch(StorefrontBase):
    def test_category_filter(self):
        html = self.c.get("/products?category=mobiles").get_data(as_text=True)
        self.assertIn("Samsung Galaxy S26 Ultra", html); self.assertNotIn("Van Heusen", html)

    def test_unknown_category(self):
        html = self.c.get("/products?category=nonexistent").get_data(as_text=True)
        self.assertIn("Category not found", html); self.assertIn("No products found", html)

    def test_search_by_name_description_and_category(self):
        self.assertIn("Bose SoundLink", self.c.get("/products?q=bluetooth+speaker").get_data(as_text=True))
        self.assertIn("Yoga Mat", self.c.get("/products?q=yoga").get_data(as_text=True))
        self.assertIn("Atomic Habits", self.c.get("/products?q=books").get_data(as_text=True))

    def test_search_no_results_message(self):
        html = self.c.get("/products?q=qwertyuiop").get_data(as_text=True)
        self.assertIn("No products found", html)

    def test_search_wildcards_are_literal(self):
        # "_" and "%" are LIKE wildcards; they must match literally, not "Canon" / "Can...".
        for q in ("Ca_on", "Can%25"):
            html = self.c.get(f"/products?q={q}").get_data(as_text=True)
            self.assertIn("No products found", html, q)

    def test_search_input_is_html_escaped(self):
        html = self.c.get("/products?q=<script>alert(1)</script>").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_sql_metacharacters_do_not_break_search(self):
        r = self.c.get("/products?q=' OR '1'='1")
        self.assertEqual(r.status_code, 200)
        self.assertIn("No products found", r.get_data(as_text=True))

    def test_offers_section(self):
        self.assertIn("Today&#39;s Deals", self.c.get("/products?section=deals").get_data(as_text=True))


class TestCart(StorefrontBase):
    def add(self, pid, **kw):
        return self.c.post("/cart/add", data={"product_id": pid, **kw},
                           headers={"X-Requested-With": "fetch"})

    def test_add_updates_count_and_cart_page(self):
        p = self.product("stock > 5")
        r = self.add(p["id"]); self.assertTrue(r.get_json()["ok"]); self.assertEqual(r.get_json()["count"], 1)
        self.assertEqual(self.add(p["id"]).get_json()["count"], 2)
        html = self.c.get("/cart").get_data(as_text=True)
        self.assertIn(p["name"], html); self.assertIn('value="2" selected', html)

    def test_out_of_stock_rejected(self):
        p = self.product("stock = 0")
        r = self.add(p["id"]); self.assertEqual(r.status_code, 409); self.assertFalse(r.get_json()["ok"])
        self.assertEqual(r.get_json()["count"], 0)

    def test_quantity_capped_at_stock(self):
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        con.execute("UPDATE products SET stock=2 WHERE id=1"); con.commit(); con.close()
        self.add(1); self.add(1)
        r = self.add(1); self.assertEqual(r.status_code, 409); self.assertEqual(r.get_json()["count"], 2)

    def test_invalid_product(self):
        self.assertEqual(self.add(99999).status_code, 404)
        self.assertEqual(self.add("abc").status_code, 404)

    def test_non_js_post_redirects_and_flashes(self):
        p = self.product("stock > 5")
        r = self.c.post("/cart/add", data={"product_id": p["id"], "next": "/products?category=mobiles"})
        self.assertEqual(r.status_code, 302); self.assertTrue(r.headers["Location"].endswith("/products?category=mobiles"))
        self.assertIn("Added", self.c.get("/").get_data(as_text=True))

    def test_open_redirect_blocked(self):
        p = self.product("stock > 5")
        for bad in ("//evil.example", "https://evil.example", "/\\evil.example"):
            r = self.c.post("/cart/add", data={"product_id": p["id"], "next": bad})
            self.assertFalse("evil" in r.headers["Location"], bad)

    def test_get_not_allowed_for_add(self):
        self.assertEqual(self.c.get("/cart/add").status_code, 405)

    def test_empty_cart_message(self):
        self.assertIn("Your cart is empty", self.c.get("/cart").get_data(as_text=True))


class TestFiltersSortPagination(StorefrontBase):
    def names(self, **kw):
        from products import models
        from database import get_main_db
        with self.app.app_context():
            db = get_main_db()
            try:
                return models.search_products(db, **kw)
            finally:
                db.close()

    def test_sort_price_ascending_and_descending(self):
        rows, *_ = self.names(sort="price_asc", per_page=100)
        asc = [r["final_price"] for r in rows]
        self.assertEqual(asc, sorted(asc))
        rows, *_ = self.names(sort="price_desc", per_page=100)
        desc = [r["final_price"] for r in rows]
        self.assertEqual(desc, sorted(desc, reverse=True))

    def test_sort_discount_and_newest(self):
        rows, *_ = self.names(sort="discount", per_page=100)
        d = [r["discount_percent"] for r in rows]; self.assertEqual(d, sorted(d, reverse=True))
        rows, *_ = self.names(sort="newest", per_page=100)
        ids = [r["id"] for r in rows]; self.assertEqual(ids, sorted(ids, reverse=True))

    def test_price_filter_uses_discounted_price(self):
        rows, total, *_ = self.names(min_price=1000, max_price=2000, per_page=100)
        self.assertGreater(total, 0)
        for r in rows:
            self.assertTrue(1000 <= r["final_price"] <= 2000, r["name"])
        html = self.c.get("/products?min_price=1000&max_price=2000").get_data(as_text=True)
        self.assertIn("Clear filters", html)

    def test_swapped_and_invalid_prices(self):
        a = self.c.get("/products?min_price=2000&max_price=1000").get_data(as_text=True)
        b = self.c.get("/products?min_price=1000&max_price=2000").get_data(as_text=True)
        self.assertEqual(a.count('class="card"'), b.count('class="card"'))
        for bad in ("abc", "-5", "1e3", "9" * 40, ""):
            self.assertEqual(self.c.get(f"/products?min_price={bad}&max_price={bad}").status_code, 200, bad)

    def test_in_stock_filter(self):
        rows, *_ = self.names(in_stock=True, per_page=100)
        self.assertTrue(all(r["stock"] > 0 for r in rows))
        self.assertNotIn("JBL PartyBox", self.c.get("/products?instock=1&q=jbl").get_data(as_text=True))
        self.assertIn("JBL PartyBox", self.c.get("/products?q=jbl").get_data(as_text=True))

    def test_pagination(self):
        r1 = self.c.get("/products").get_data(as_text=True)
        r2 = self.c.get("/products?page=2").get_data(as_text=True)
        r4 = self.c.get("/products?page=5").get_data(as_text=True)      # 50 items / 12 per page = 5 pages
        self.assertEqual(r1.count('class="card"'), 12)
        self.assertEqual(r2.count('class="card"'), 12)
        self.assertIn("Showing 1–12 of 50", r1); self.assertIn("Showing 49–50 of 50", r4)
        self.assertEqual(r4.count('class="card"'), 2)                   # out-of-range page clamps to last
        self.assertIn('rel="next"', r1); self.assertNotIn('rel="next"', r4)
        self.assertEqual(self.c.get("/products?page=abc").status_code, 200)
        self.assertEqual(self.c.get("/products?page=-3").status_code, 200)

    def test_pagination_preserves_filters(self):
        html = self.c.get("/products?sort=price_asc").get_data(as_text=True)
        self.assertIn("sort=price_asc", html.split('aria-label="Pagination"')[1])

    def test_multi_word_search_requires_all_words(self):
        self.assertIn("Bose SoundLink Max", self.c.get("/products?q=portable+speaker").get_data(as_text=True))
        self.assertIn("No products found", self.c.get("/products?q=portable+banana").get_data(as_text=True))

    def test_sort_param_cannot_inject_sql(self):
        r = self.c.get("/products?sort=price_asc;DROP TABLE products;--")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.get("/products?sort=(SELECT 1)").status_code, 200)
        self.assertEqual(sqlite3.connect(self.app.config["MAIN_DB"]).execute("SELECT COUNT(*) FROM products").fetchone()[0], 50)

    def test_category_counts_in_sidebar(self):
        self.assertIn('<span class="n">5</span>', self.c.get("/products").get_data(as_text=True))  # every category has 5

    def test_sql_discount_matches_python(self):
        from products import models
        from database import get_main_db
        with self.app.app_context():
            db = get_main_db()
            for r in db.execute("SELECT p.price, p.discount_percent, "
                                f"{models.FINAL} AS f FROM products p"):
                self.assertEqual(r["f"], models.discounted_price(r["price"], r["discount_percent"]))
            db.close()


class TestEveryProductHasWorkingImage(StorefrontBase):
    def test_all_50_products_show_their_photo_and_file_is_served(self):
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        ids = [r[0] for r in con.execute("SELECT id FROM products")]; con.close()
        self.assertEqual(len(ids), 50)
        for pid in ids:
            html = self.c.get(f"/product/{pid}").get_data(as_text=True)
            src = re.search(r'id="gallery-main" src="([^"]+)"', html).group(1)
            self.assertIn(f"/images/products/{pid}-", src)
            r = self.c.get(src)
            self.assertEqual(r.status_code, 200, src); self.assertGreater(len(r.data), 500, src)


class TestProductDetail(StorefrontBase):
    def test_detail_page_content(self):
        p = self.product("name LIKE 'Canon%'")
        html = self.c.get(f"/product/{p['id']}").get_data(as_text=True)
        for needle in (p["name"], "Customer reviews", "Sharp photos", "1 review", "You save", "Add to Cart", "Quantity"):
            self.assertIn(needle, html)

    def test_detail_404s(self):
        self.assertEqual(self.c.get("/product/99999").status_code, 404)
        self.assertEqual(self.c.get("/product/abc").status_code, 404)
        self.assertEqual(self.c.get("/product/1%20OR%201=1").status_code, 404)

    def test_out_of_stock_detail_disables_buying(self):
        p = self.product("stock = 0")
        html = self.c.get(f"/product/{p['id']}").get_data(as_text=True)
        self.assertIn("Out of stock", html)
        self.assertIn("disabled", html)

    def test_review_text_is_escaped(self):
        p = self.product("name LIKE 'Atomic%'")
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        con.execute("INSERT INTO reviews(product_id,user_id,rating,comment) VALUES (?,?,?,?)",
                    (p["id"], 2, 3, "<script>alert('x')</script>"))
        con.commit(); con.close()
        html = self.c.get(f"/product/{p['id']}").get_data(as_text=True)
        self.assertNotIn("<script>alert('x')</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_no_reviews_message_and_related_products(self):
        p = self.product("name LIKE 'DJI%'")
        html = self.c.get(f"/product/{p['id']}").get_data(as_text=True)
        self.assertIn("No reviews yet", html)
        self.assertIn("More in Electronics", html)

    def test_gallery_falls_back_to_category_image_and_uses_uploaded_files(self):
        # every seeded product has its own photo; a product WITHOUT one falls back to the category icon
        con = sqlite3.connect(self.app.config["MAIN_DB"])
        cat = con.execute("SELECT id FROM categories WHERE slug='books'").fetchone()[0]
        pid = con.execute("INSERT INTO products(name,description,category_id,price,stock) VALUES (?,?,?,?,?)",
                          ("Fallback Test Book", "x", cat, 100, 5)).lastrowid
        con.commit(); con.close()
        p = {"id": pid}
        self.assertIn("images/categories/books.svg", self.c.get(f"/product/{p['id']}").get_data(as_text=True))
        path = os.path.join(self.app.static_folder, "images", "products", f"{p['id']}-test-front.svg")
        thumbs = path.replace("front", "side")
        try:
            for f in (path, thumbs):
                with open(f, "w") as fh:
                    fh.write("<svg xmlns='http://www.w3.org/2000/svg'/>")
            html = self.c.get(f"/product/{p['id']}").get_data(as_text=True)
            self.assertIn(f"{p['id']}-test-front.svg", html); self.assertIn("data-gallery-thumb", html)
        finally:
            for f in (path, thumbs):
                if os.path.exists(f): os.remove(f)

    def test_add_with_quantity_from_detail_page(self):
        p = self.product("stock > 20")
        r = self.c.post("/cart/add", data={"product_id": p["id"], "quantity": 3}, headers={"X-Requested-With": "fetch"})
        self.assertEqual(r.get_json()["count"], 3)

    def test_cards_link_to_detail_page(self):
        p = self.product("name LIKE 'Canon%'")
        self.assertIn(f"/product/{p['id']}", self.c.get("/").get_data(as_text=True))


class TestSuggestions(StorefrontBase):
    def test_short_query_returns_nothing(self):
        self.assertEqual(self.c.get("/search/suggest?q=a").get_json()["suggestions"], [])
        self.assertEqual(self.c.get("/search/suggest").get_json()["suggestions"], [])

    def test_product_and_category_suggestions(self):
        s = self.c.get("/search/suggest?q=canon").get_json()["suggestions"]
        self.assertTrue(any("Canon" in x["label"] and x["url"].startswith("/product/") for x in s))
        s = self.c.get("/search/suggest?q=mob").get_json()["suggestions"]
        self.assertEqual(s[0]["meta"], "Category"); self.assertIn("category=mobiles", s[0]["url"])

    def test_suggestions_safe_with_special_input(self):
        for q in ("' OR 1=1 --", "%%", "<script>", "a" * 500):
            r = self.c.get("/search/suggest", query_string={"q": q})
            self.assertEqual(r.status_code, 200, q)
            self.assertIsInstance(r.get_json()["suggestions"], list)

    def test_search_box_wired_to_suggest_endpoint(self):
        self.assertIn('data-suggest-url="/search/suggest"', self.c.get("/").get_data(as_text=True))


class TestBothModes(unittest.TestCase):
    """Storefront must work identically in both security modes (no vulnerable code exists yet)."""
    def test_pages_in_each_mode(self):
        for mode in ("secure", "vulnerable"):
            with self.subTest(mode=mode):
                app = make_app(mode); c = app.test_client()
                self.assertEqual(app.config["SECURITY_MODE"], mode)
                for url in ("/", "/products", "/products?q=shirt&sort=price_asc&page=2", "/products?category=books", "/product/1", "/search/suggest?q=sh", "/cart"):
                    self.assertEqual(c.get(url).status_code, 200, (mode, url))
                app._tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
