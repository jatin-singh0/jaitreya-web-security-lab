# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Shopping cart (session for guests, database for logged-in users) and
wishlist (always database-backed, requires login)."""
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

import cart.service as cart_service
from auth.security import current_user_id, login_required
from database import get_main_db

bp = Blueprint("cart", __name__)


def cart_count():
    return cart_service.count(current_user_id())


def _safe_next(value):
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return url_for("shop.index")


def _respond(ok, message, status=200, next_url=None):
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=ok, message=message, count=cart_count()), status
    flash(message, "success" if ok else "error")
    return redirect(_safe_next(next_url))


@bp.post("/cart/add")
def add():
    pid = request.form.get("product_id", type=int)
    qty = max(1, min(request.form.get("quantity", 1, type=int) or 1, cart_service.MAX_PER_ITEM))
    next_url = request.form.get("next")
    db = get_main_db()
    try:
        product = db.execute("SELECT id, name, stock FROM products WHERE id = ?", (pid,)).fetchone() \
            if pid else None
    finally:
        db.close()
    if product is None:
        return _respond(False, "That product could not be found.", 404, next_url)
    if product["stock"] <= 0:
        return _respond(False, f"{product['name']} is out of stock.", 409, next_url)

    ok, have = cart_service.add(current_user_id(), product, qty)
    if not ok:
        return _respond(False, f"You already have the maximum available ({have}) in your cart.",
                        409, next_url)
    return _respond(True, f"Added {product['name']} to your cart.", 200, next_url)


@bp.get("/cart")
def view():
    lines, total = cart_service.lines_and_total(current_user_id())
    return render_template("cart.html", lines=lines, total=total)


@bp.post("/cart/update")
def update():
    pid = request.form.get("product_id", type=int)
    qty = request.form.get("quantity", type=int)
    if pid is None or qty is None:
        return _respond(False, "Invalid request.", 400)
    cart_service.update(current_user_id(), pid, max(0, min(qty, cart_service.MAX_PER_ITEM)))
    return redirect(url_for("cart.view"))


@bp.post("/cart/remove")
def remove():
    pid = request.form.get("product_id", type=int)
    if pid is not None:
        cart_service.remove(current_user_id(), pid)
    return redirect(url_for("cart.view"))


# ---- wishlist (always requires login) --------------------------------------

@bp.get("/wishlist")
@login_required
def wishlist():
    db = get_main_db()
    try:
        rows = db.execute(
            "SELECT w.product_id, p.*, c.slug AS category_slug FROM wishlist w "
            "JOIN products p ON p.id = w.product_id JOIN categories c ON c.id = p.category_id "
            "WHERE w.user_id = ? ORDER BY w.id DESC", (current_user_id(),)).fetchall()
    finally:
        db.close()
    return render_template("wishlist.html", items=rows)


@bp.post("/wishlist/add")
@login_required
def wishlist_add():
    pid = request.form.get("product_id", type=int)
    next_url = request.form.get("next")
    db = get_main_db()
    try:
        exists = db.execute("SELECT 1 FROM products WHERE id = ?", (pid,)).fetchone() if pid else None
        if exists:
            db.execute("INSERT OR IGNORE INTO wishlist(user_id, product_id) VALUES (?, ?)",
                      (current_user_id(), pid))
            db.commit()
    finally:
        db.close()
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=bool(exists))
    flash("Added to your wishlist." if exists else "That product could not be found.",
         "success" if exists else "error")
    return redirect(_safe_next(next_url))


@bp.post("/wishlist/remove")
@login_required
def wishlist_remove():
    pid = request.form.get("product_id", type=int)
    db = get_main_db()
    try:
        db.execute("DELETE FROM wishlist WHERE user_id = ? AND product_id = ?",
                  (current_user_id(), pid))
        db.commit()
    finally:
        db.close()
    return redirect(url_for("cart.wishlist"))


@bp.post("/wishlist/move")
@login_required
def wishlist_move():
    pid = request.form.get("product_id", type=int)
    db = get_main_db()
    try:
        product = db.execute("SELECT id, name, stock FROM products WHERE id = ?", (pid,)).fetchone() \
            if pid else None
        if product and product["stock"] > 0:
            cart_service.add(current_user_id(), product, 1)
        db.execute("DELETE FROM wishlist WHERE user_id = ? AND product_id = ?",
                  (current_user_id(), pid))
        db.commit()
    finally:
        db.close()
    flash(f"Moved {product['name']} to your cart." if product else "That product could not be moved.",
         "success" if product else "error")
    return redirect(url_for("cart.wishlist"))
