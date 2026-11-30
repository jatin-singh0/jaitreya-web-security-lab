# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Checkout and order history/detail (always on the main database)."""
import secrets

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

import cart.service as cart_service
from auth.security import current_role, current_user_id, login_required
from csrf import csrf_protect
from database import get_main_db
from secure import idor as secure_idor
from vulnerable import idor as vulnerable_idor

bp = Blueprint("orders", __name__)


def _generate_order_code(db):
    for _ in range(5):
        code = "SS-" + secrets.token_hex(4).upper()
        if not db.execute("SELECT 1 FROM orders WHERE order_code = ?", (code,)).fetchone():
            return code
    raise RuntimeError("Could not generate a unique order code.")


@bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    user_id = current_user_id()
    lines, total = cart_service.lines_and_total(user_id)
    if not lines:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart.view"))

    if request.method == "POST":
        from csrf import validate_csrf
        if not validate_csrf(request.form.get("csrf_token", "")):
            flash("Your form session expired. Please try again.", "error")
            return redirect(url_for("orders.checkout"))

        fields = {k: request.form.get(k, "").strip() for k in
                  ("full_name", "phone", "address_line", "city", "state", "pincode")}
        if any(not v for v in fields.values()):
            flash("Please fill in every delivery address field.", "error")
            return render_template("checkout.html", lines=lines, total=total, form=request.form)

        db = get_main_db()
        try:
            shortages = []
            for line in lines:
                fresh = db.execute("SELECT stock FROM products WHERE id = ?",
                                   (line["p"]["id"],)).fetchone()
                if not fresh or fresh["stock"] < line["qty"]:
                    shortages.append(line["p"]["name"])
            if shortages:
                flash("Not enough stock for: " + ", ".join(shortages) + ". Please update your cart.",
                     "error")
                return redirect(url_for("cart.view"))

            address = (f"{fields['full_name']}, {fields['address_line']}, {fields['city']}, "
                      f"{fields['state']} {fields['pincode']} (Phone: {fields['phone']})")
            order_code = _generate_order_code(db)
            cur = db.execute(
                "INSERT INTO orders(order_code, user_id, total, status, address) "
                "VALUES (?, ?, ?, 'Placed', ?)", (order_code, user_id, total, address))
            order_id = cur.lastrowid
            for line in lines:
                db.execute(
                    "INSERT INTO order_items(order_id, product_id, quantity, unit_price) "
                    "VALUES (?, ?, ?, ?)", (order_id, line["p"]["id"], line["qty"], line["unit"]))
                db.execute("UPDATE products SET stock = stock - ? WHERE id = ?",
                          (line["qty"], line["p"]["id"]))
            db.commit()
        finally:
            db.close()

        cart_service.clear(user_id)
        flash(f"Order placed! Your order code is {order_code}.", "success")
        return redirect(url_for("orders.detail", order_id=order_id))

    return render_template("checkout.html", lines=lines, total=total, form={})


@bp.route("/orders")
@login_required
def history():
    db = get_main_db()
    try:
        rows = db.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC", (current_user_id(),)).fetchall()
    finally:
        db.close()
    return render_template("orders_list.html", orders=rows)


@bp.route("/orders/<int:order_id>")
@login_required
def detail(order_id):
    db = get_main_db()
    try:
        order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is None:
            abort(404)
        viewer = db.execute("SELECT id, role FROM users WHERE id = ?", (current_user_id(),)).fetchone()
        authorize = (vulnerable_idor.authorize if current_app.config["SECURITY_MODE"] == "vulnerable"
                    else secure_idor.authorize)
        if not authorize(order, viewer):
            abort(403)
        items = db.execute(
            "SELECT oi.*, p.name, p.category_id, c.slug AS category_slug FROM order_items oi "
            "JOIN products p ON p.id = oi.product_id JOIN categories c ON c.id = p.category_id "
            "WHERE oi.order_id = ?", (order_id,)).fetchall()
        owner = db.execute("SELECT username, full_name FROM users WHERE id = ?",
                           (order["user_id"],)).fetchone()
    finally:
        db.close()
    viewing_other = order["user_id"] != current_user_id()
    return render_template("order_detail.html", order=order, items=items, owner=owner,
                           viewing_other=viewing_other)
