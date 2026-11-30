# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Storefront product queries (main DB). Every value is bound as a parameter;
sort order comes from a fixed whitelist, never from user text."""

SECTION_TITLES = {
    "trending": "Trending Products",
    "bestseller": "Best Sellers",
    "deals": "Today's Deals",
    "recommended": "Recommended for You",
    "new": "New Arrivals",
}

PER_PAGE = 12
MAX_TERMS = 5
MAX_PRICE = 10_000_000

# Discounted price, rounded half-up. Must match discounted_price() below.
FINAL = "CAST((p.price * (100 - p.discount_percent) + 50) / 100 AS INTEGER)"

_FROM = "FROM products p JOIN categories c ON c.id = p.category_id"
_BASE = (f"SELECT p.*, c.name AS category_name, c.slug AS category_slug, "
         f"{FINAL} AS final_price {_FROM}")

SORTS = {  # key -> (label, ORDER BY fragment)
    "popularity": ("Popularity", "p.rating DESC, p.id"),
    "price_asc": ("Price: Low to High", f"{FINAL} ASC, p.id"),
    "price_desc": ("Price: High to Low", f"{FINAL} DESC, p.id"),
    "discount": ("Biggest discount", "p.discount_percent DESC, p.id"),
    "newest": ("Newest first", "p.id DESC"),
}
DEFAULT_SORT = "popularity"


def discounted_price(price, percent):
    return int((price * (100 - (percent or 0)) + 50) // 100)


def get_categories(db):
    return db.execute("SELECT id, name, slug FROM categories ORDER BY id").fetchall()


def products_by_section(db, section, limit=8):
    return db.execute(_BASE + " WHERE p.section = ? ORDER BY p.rating DESC, p.id LIMIT ?",
                      (section, limit)).fetchall()


def featured_offers(db, limit=3):
    return db.execute(_BASE + " WHERE p.stock > 0 ORDER BY p.discount_percent DESC, p.price DESC LIMIT ?",
                      (limit,)).fetchall()


def max_discount(db):
    return db.execute("SELECT COALESCE(MAX(discount_percent), 0) FROM products").fetchone()[0]


def _like(term):
    esc = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{esc}%"


def _terms(q):
    return q.split()[:MAX_TERMS]


_TERM_SQL = ("(p.name LIKE ? ESCAPE '\\' OR p.description LIKE ? ESCAPE '\\' "
             "OR c.name LIKE ? ESCAPE '\\')")


def _where(q="", category_slug="", section="", min_price=None, max_price=None, in_stock=False):
    where, params = [], []
    for term in _terms(q):          # every word must match name, description or category
        where.append(_TERM_SQL)
        params += [_like(term)] * 3
    if category_slug:
        where.append("c.slug = ?"); params.append(category_slug)
    if section:
        where.append("p.section = ?"); params.append(section)
    if min_price is not None:
        where.append(f"{FINAL} >= ?"); params.append(min_price)
    if max_price is not None:
        where.append(f"{FINAL} <= ?"); params.append(max_price)
    if in_stock:
        where.append("p.stock > 0")
    return (" WHERE " + " AND ".join(where)) if where else "", params


def search_products(db, q="", category_slug="", section="", min_price=None, max_price=None,
                    in_stock=False, sort=DEFAULT_SORT, page=1, per_page=PER_PAGE):
    """Return (rows, total, page, pages) for one page of results."""
    where, params = _where(q, category_slug, section, min_price, max_price, in_stock)
    total = db.execute(f"SELECT COUNT(*) {_FROM}{where}", params).fetchone()[0]
    pages = max(1, -(-total // per_page))
    page = min(max(1, page), pages)
    order = SORTS.get(sort, SORTS[DEFAULT_SORT])[1]
    rows = db.execute(f"{_BASE}{where} ORDER BY {order} LIMIT ? OFFSET ?",
                      params + [per_page, (page - 1) * per_page]).fetchall()
    return rows, total, page, pages


def category_counts(db, q=""):
    where, params = _where(q)
    rows = db.execute(f"SELECT c.slug, COUNT(*) {_FROM}{where} GROUP BY c.slug", params).fetchall()
    return {r[0]: r[1] for r in rows}


def get_product(db, product_id):
    return db.execute(_BASE + " WHERE p.id = ?", (product_id,)).fetchone()


def get_reviews(db, product_id):
    return db.execute(
        "SELECT r.rating, r.comment, r.created_at, u.full_name FROM reviews r "
        "JOIN users u ON u.id = r.user_id WHERE r.product_id = ? ORDER BY r.id DESC",
        (product_id,)).fetchall()


def related_products(db, product, limit=4):
    return db.execute(
        _BASE + " WHERE p.category_id = ? AND p.id != ? ORDER BY (p.stock > 0) DESC, p.rating DESC, p.id LIMIT ?",
        (product["category_id"], product["id"], limit)).fetchall()


def suggestions(db, q, limit=6):
    """Product-name and category suggestions for the search box."""
    if len(q.strip()) < 2:
        return []
    out = []
    for c in db.execute("SELECT name, slug FROM categories WHERE name LIKE ? ESCAPE '\\' ORDER BY id LIMIT 2",
                        (_like(q.strip()),)):
        out.append({"label": c["name"], "meta": "Category", "slug": c["slug"], "id": None})
    where, params = _where(q)
    for p in db.execute(f"SELECT p.id, p.name, c.name AS cat {_FROM}{where} ORDER BY p.rating DESC, p.id LIMIT ?",
                        params + [limit]):
        out.append({"label": p["name"], "meta": p["cat"], "slug": None, "id": p["id"]})
    return out[:limit]


# ---- helpers for the lab-sourced (vulnerable-mode demo) listing -----------

def sort_rows(rows, sort):
    rows = list(rows)
    if sort == "price_asc":
        rows.sort(key=lambda r: r["final_price"])
    elif sort == "price_desc":
        rows.sort(key=lambda r: r["final_price"], reverse=True)
    elif sort == "discount":
        rows.sort(key=lambda r: r["discount_percent"], reverse=True)
    elif sort == "newest":
        rows.sort(key=lambda r: r["id"], reverse=True)
    return rows


def paginate_rows(rows, page, per_page=PER_PAGE):
    total = len(rows)
    pages = max(1, -(-total // per_page))
    page = min(max(1, page), pages)
    start = (page - 1) * per_page
    return rows[start:start + per_page], total, page, pages


def add_review(db, product_id, user_id, rating, comment):
    db.execute("INSERT INTO reviews(product_id, user_id, rating, comment) VALUES (?, ?, ?, ?)",
              (product_id, user_id, rating, comment))
    db.commit()
