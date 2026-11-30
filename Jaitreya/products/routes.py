# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Storefront browsing: home, listing/search/filter, product detail, reviews.

SECURE mode (default) behaves exactly like the normal, fully-functional
Phase 1-3 storefront: /products and /product/<id> always read the real main
catalog. VULNERABLE mode is a developer-only demo configuration: those same
two pages switch to the isolated lab catalog through the intentionally
flawed vulnerable/ modules (see their docstrings), which is how the SQL
Injection demos stay reachable through ordinary site navigation with no
separate "Security Lab" page. The search-results heading and review text
go through vulnerable/secure xss.py the same way, for the XSS demo.
"""
import os

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, url_for)

import config
from auth.security import current_user_id, login_required
from csrf import csrf_protect
from database import get_lab_db, get_main_db
from products import models
from secure import filters as secure_filters
from secure import product_lookup as secure_lookup
from secure import search as secure_search
from secure import xss as secure_xss
from vulnerable import filters as vulnerable_filters
from vulnerable import product_lookup as vulnerable_lookup
from vulnerable import search as vulnerable_search
from vulnerable import xss as vulnerable_xss

bp = Blueprint("shop", __name__)
_IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".svg")


def _xss_render(text, category, route):
    mode = current_app.config["SECURITY_MODE"]
    return (vulnerable_xss.render(text, category, route) if mode == "vulnerable"
           else secure_xss.render(text, category, route))


def _int_arg(name, minimum=0):
    try:
        value = int(request.args.get(name, "").strip())
    except ValueError:
        return None
    return min(value, models.MAX_PRICE) if value >= minimum else None


def gallery_image_urls(product_id, category_slug):
    """All uploaded photos on disk for this product id, newest-named first,
    falling back to the category icon when none were ever uploaded."""
    folder = os.path.join(current_app.static_folder, "images", "products")
    names = []
    if os.path.isdir(folder):
        names = sorted(f for f in os.listdir(folder)
                       if f.startswith(f"{product_id}-") and f.lower().endswith(_IMG_EXT))
    if names:
        return [url_for("static", filename=f"images/products/{n}") for n in names]
    return [url_for("static", filename=f"images/categories/{category_slug}.svg")]


def gallery_images(product):
    return gallery_image_urls(product["id"], product["category_slug"])


def product_thumb(product_id, category_slug):
    """The single image to use wherever a product shows as a thumbnail
    (home grid, listing cards, cart, wishlist, order rows): the
    admin-uploaded photo if one exists on disk, else the category icon.
    Call with the real products.id and the category slug explicitly --
    a joined row's own 'id' (e.g. an order_items row) is not the same
    thing, so this never guesses it from a whole row."""
    return gallery_image_urls(product_id, category_slug)[0]


@bp.route("/")
def index():
    db = get_main_db()
    try:
        sections = [(key, title, models.products_by_section(db, key))
                    for key, title in models.SECTION_TITLES.items()]
        return render_template("index.html", offers=models.featured_offers(db),
                               max_off=models.max_discount(db),
                               sections=[s for s in sections if s[2]])
    finally:
        db.close()


def _products_lab(q, category_slug, sort, page):
    """VULNERABLE mode: /products is served from the isolated lab catalog."""
    mode = current_app.config["SECURITY_MODE"]
    lab_db = get_lab_db()
    try:
        categories = [{"id": r["id"], "name": r["name"], "slug": r["slug"]}
                      for r in lab_db.execute("SELECT id, name, slug FROM lab_categories ORDER BY id")]
    finally:
        lab_db.close()
    # Used only to highlight the sidebar; the lab demo never gates on this,
    # because the whole point is that the category value is untrusted input
    # fed straight to the query, not a validated choice from this list.
    active = next((c for c in categories if c["slug"] == category_slug), None)
    unknown_category = False

    if q:
        rows, _ = (vulnerable_search.search(q) if mode == "vulnerable" else secure_search.search(q))
    elif category_slug:
        rows, _ = (vulnerable_filters.filter_by_category(category_slug) if mode == "vulnerable"
                  else secure_filters.filter_by_category(category_slug))
    else:
        rows, _ = secure_search.search("")  # no user input at all here: always the safe baseline listing

    rows = models.sort_rows(rows, sort)
    items, total, page, pages = models.paginate_rows(rows, page)
    return categories, active, unknown_category, items, total, page, pages


@bp.route("/products")
def products():
    q = request.args.get("q", "").strip()[:100]
    category_slug = request.args.get("category", "").strip()
    section = request.args.get("section", "").strip()
    if section not in models.SECTION_TITLES:
        section = ""
    sort = request.args.get("sort", "")
    if sort not in models.SORTS:
        sort = models.DEFAULT_SORT
    min_price, max_price = _int_arg("min_price"), _int_arg("max_price")
    if min_price is not None and max_price is not None and min_price > max_price:
        min_price, max_price = max_price, min_price
    in_stock = request.args.get("instock") == "1"
    page = _int_arg("page", 1) or 1

    lab_sourced = current_app.config["SECURITY_MODE"] == "vulnerable"
    q_markup = _xss_render(q, "XSS - Search Results", "/products") if q else q

    if lab_sourced:
        categories, active, unknown_category, items, total, page, pages = _products_lab(
            q, category_slug, sort, page)
        counts, filters_active = {}, False
        base = {"q": q or None, "category": active["slug"] if active else None, "sort": None}

        def page_url(n):
            return url_for("shop.products", **{**base, "page": n if n > 1 else None})

        def category_url(slug):
            return url_for("shop.products", category=slug, q=q or None)

        all_url = url_for("shop.products", q=q or None)
        clear_url = all_url
        section_title = None
        first = (page - 1) * models.PER_PAGE + 1 if total else 0
        return render_template(
            "products.html", items=items, total=total, page=page, pages=pages,
            first=first, last=first + len(items) - 1 if items else 0,
            q=q, q_markup=q_markup, active_category=active, unknown_category=unknown_category,
            section=section, section_title=section_title, categories=categories, counts=counts,
            sorts=models.SORTS, sort=sort, min_price=None, max_price=None, in_stock=False,
            filters_active=filters_active, page_url=page_url, category_url=category_url,
            all_url=all_url, clear_url=clear_url, lab_sourced=True)

    db = get_main_db()
    try:
        categories = models.get_categories(db)
        active = next((c for c in categories if c["slug"] == category_slug), None)
        unknown_category = bool(category_slug) and active is None
        if unknown_category:
            items, total, page, pages = [], 0, 1, 1
        else:
            items, total, page, pages = models.search_products(
                db, q, active["slug"] if active else "", section,
                min_price, max_price, in_stock, sort, page)
        counts = models.category_counts(db, q)
    finally:
        db.close()

    base = {"q": q or None, "category": active["slug"] if active else None,
            "section": section or None, "sort": sort if sort != models.DEFAULT_SORT else None,
            "min_price": min_price, "max_price": max_price, "instock": "1" if in_stock else None}

    def page_url(n):
        return url_for("shop.products", **{**base, "page": n if n > 1 else None})

    def category_url(slug):
        keep = {k: base[k] for k in ("q", "sort", "min_price", "max_price", "instock")}
        return url_for("shop.products", category=slug, **keep)

    filters_active = any(v is not None for v in (min_price, max_price)) or in_stock
    first = (page - 1) * models.PER_PAGE + 1 if total else 0
    return render_template(
        "products.html", items=items, total=total, page=page, pages=pages,
        first=first, last=first + len(items) - 1 if items else 0,
        q=q, q_markup=q_markup, active_category=active, unknown_category=unknown_category,
        section=section, section_title=models.SECTION_TITLES.get(section),
        categories=categories, counts=counts, sorts=models.SORTS, sort=sort,
        min_price=min_price, max_price=max_price, in_stock=in_stock,
        filters_active=filters_active, page_url=page_url, category_url=category_url,
        all_url=url_for("shop.products", **{k: base[k] for k in ("q", "sort", "min_price", "max_price", "instock")}),
        clear_url=url_for("shop.products", **{k: base[k] for k in ("q", "category", "section", "sort")}),
        lab_sourced=False)


@bp.route("/product/<product_id>")
def product_detail(product_id):
    mode = current_app.config["SECURITY_MODE"]
    if mode == "vulnerable":
        row, _ = vulnerable_lookup.lookup(product_id)
        if row is None:
            abort(404)
        return render_template("product_details.html", p=row, reviews=[], related=[],
                               images=gallery_image_urls(row["id"], row["category_slug"]),
                               max_qty=max(1, min(row["stock"], 10)), lab_sourced=True)

    if not str(product_id).isdigit():
        abort(404)
    db = get_main_db()
    try:
        product = models.get_product(db, int(product_id))
        if product is None:
            abort(404)
        reviews = models.get_reviews(db, int(product_id))
        reviews = [dict(r, comment_markup=_xss_render(r["comment"], "XSS - Product Review",
                                                      "/product/<id>")) for r in reviews]
        related = models.related_products(db, product)
    finally:
        db.close()
    return render_template("product_details.html", p=product, reviews=reviews, related=related,
                           images=gallery_images(product),
                           max_qty=max(1, min(product["stock"], 10)), lab_sourced=False)


@bp.post("/product/<int:product_id>/review")
@login_required
def submit_review(product_id):
    mode = current_app.config["SECURITY_MODE"]
    if mode != "vulnerable":  # the review FORM is the CSRF demo surface
        from csrf import validate_csrf
        if not validate_csrf(request.form.get("csrf_token", "")):
            abort(400, description="Missing or invalid CSRF token.")
    from security_log import log_test
    log_test("CSRF - Submit Review", "/product/<id>/review", mode,
             "enforced" if mode != "vulnerable" else "skipped")

    rating = request.form.get("rating", type=int)
    comment = request.form.get("comment", "").strip()[:500]
    db = get_main_db()
    try:
        product = db.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
        if product and rating in (1, 2, 3, 4, 5) and comment:
            models.add_review(db, product_id, current_user_id(), rating, comment)
            flash("Thanks for your review!", "success")
        else:
            flash("Please choose a rating (1-5) and write a short comment.", "error")
    finally:
        db.close()
    return redirect(url_for("shop.product_detail", product_id=product_id))


@bp.route("/search/suggest")
def suggest():
    q = request.args.get("q", "").strip()[:100]
    db = get_main_db()
    try:
        found = models.suggestions(db, q)
    finally:
        db.close()
    out = [{"label": s["label"], "meta": s["meta"],
            "url": url_for("shop.product_detail", product_id=s["id"]) if s["id"]
            else url_for("shop.products", category=s["slug"])} for s in found]
    return jsonify(suggestions=out)


@bp.route("/about")
def about():
    return render_template("about.html")


@bp.route("/contact")
def contact():
    return render_template("contact.html")
