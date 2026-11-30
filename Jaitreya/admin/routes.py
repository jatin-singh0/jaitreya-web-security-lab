# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Administrator dashboard: products, categories, users, orders.

Every POST here is always CSRF-protected and always requires the admin
role, in both SECURITY_MODE settings -- none of this is part of the
educational vulnerability demonstrations.
"""
import os

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

import config
from auth.security import admin_required
from csrf import csrf_protect
from database import get_main_db

bp = Blueprint("admin", __name__, url_prefix="/admin")

VALID_STATUSES = ("Placed", "Packed", "Shipped", "Delivered", "Cancelled")


@bp.get("")
def dashboard_redirect():
    return redirect(url_for("admin.dashboard"))


@bp.get("/")
@admin_required
def dashboard():
    db = get_main_db()
    try:
        stats = {
            "products": db.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "orders": db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "revenue": db.execute(
                "SELECT COALESCE(SUM(total),0) FROM orders WHERE status != 'Cancelled'").fetchone()[0],
        }
        low_stock = db.execute("SELECT id, name, stock FROM products WHERE stock <= 5 ORDER BY stock").fetchall()
        recent_orders = db.execute(
            "SELECT o.*, u.username FROM orders o JOIN users u ON u.id = o.user_id "
            "ORDER BY o.id DESC LIMIT 5").fetchall()
    finally:
        db.close()
    return render_template("admin/dashboard.html", stats=stats, low_stock=low_stock,
                           recent_orders=recent_orders)


@bp.get("/products")
@admin_required
def products():
    db = get_main_db()
    try:
        rows = db.execute(
            "SELECT p.*, c.name AS category_name FROM products p "
            "JOIN categories c ON c.id = p.category_id ORDER BY p.id DESC").fetchall()
    finally:
        db.close()
    return render_template("admin/products.html", items=rows)


def _products_image_folder():
    folder = os.path.join(current_app.static_folder, "images", "products")
    os.makedirs(folder, exist_ok=True)
    return folder


def _save_image(file_storage, product_id):
    if not file_storage or not file_storage.filename:
        return None
    name = secure_filename(file_storage.filename)
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in config.ALLOWED_IMAGE_EXT:
        return "Image must be one of: " + ", ".join(sorted(config.ALLOWED_IMAGE_EXT))
    folder = _products_image_folder()
    file_storage.save(os.path.join(folder, f"{product_id}-{name}"))
    return None


def _product_images(product_id):
    """Uploaded image filenames on disk for this product, for the edit
    page's gallery -- each one deletable on its own."""
    folder = _products_image_folder()
    prefix = f"{product_id}-"
    names = sorted(f for f in os.listdir(folder) if f.startswith(prefix))
    return [{"filename": n, "url": url_for("static", filename=f"images/products/{n}")} for n in names]


def _product_form_data(db):
    return db.execute("SELECT id, name FROM categories ORDER BY name").fetchall()


@bp.route("/products/new", methods=["GET", "POST"])
@admin_required
@csrf_protect
def product_new():
    db = get_main_db()
    try:
        categories = _product_form_data(db)
        if request.method == "POST":
            errors = _validate_product_form(request.form)
            if errors:
                for e in errors:
                    flash(e, "error")
                return render_template("admin/product_form.html", categories=categories,
                                       product=request.form, mode="new"), 400
            cur = db.execute(
                "INSERT INTO products(name, description, category_id, price, discount_percent, "
                "stock, rating, section) VALUES (?,?,?,?,?,?,?,?)",
                (request.form["name"].strip(), request.form.get("description", "").strip(),
                 int(request.form["category_id"]), float(request.form["price"]),
                 int(request.form.get("discount_percent") or 0), int(request.form["stock"]),
                 float(request.form.get("rating") or 4.0), request.form.get("section", "recommended")))
            db.commit()
            img_error = _save_image(request.files.get("image"), cur.lastrowid)
            if img_error:
                flash(img_error, "error")
            flash("Product added.", "success")
            return redirect(url_for("admin.products"))
    finally:
        db.close()
    return render_template("admin/product_form.html", categories=categories, product={}, mode="new")


def _validate_product_form(form):
    errors = []
    if not form.get("name", "").strip():
        errors.append("Product name is required.")
    for field, label in (("price", "Price"), ("stock", "Stock"), ("category_id", "Category")):
        if not form.get(field, "").strip():
            errors.append(f"{label} is required.")
    try:
        if float(form.get("price", 0)) <= 0:
            errors.append("Price must be greater than zero.")
    except ValueError:
        errors.append("Price must be a number.")
    try:
        if int(form.get("stock", 0)) < 0:
            errors.append("Stock cannot be negative.")
    except ValueError:
        errors.append("Stock must be a whole number.")
    return errors


@bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
@csrf_protect
def product_edit(product_id):
    db = get_main_db()
    try:
        product = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if product is None:
            abort(404)
        categories = _product_form_data(db)
        if request.method == "POST":
            errors = _validate_product_form(request.form)
            if errors:
                for e in errors:
                    flash(e, "error")
                return render_template("admin/product_form.html", categories=categories,
                                       product=request.form, mode="edit", product_id=product_id), 400
            db.execute(
                "UPDATE products SET name=?, description=?, category_id=?, price=?, "
                "discount_percent=?, stock=?, rating=?, section=? WHERE id=?",
                (request.form["name"].strip(), request.form.get("description", "").strip(),
                 int(request.form["category_id"]), float(request.form["price"]),
                 int(request.form.get("discount_percent") or 0), int(request.form["stock"]),
                 float(request.form.get("rating") or 4.0), request.form.get("section", "recommended"),
                 product_id))
            db.commit()
            img_error = _save_image(request.files.get("image"), product_id)
            if img_error:
                flash(img_error, "error")
            flash("Product updated.", "success")
            return redirect(url_for("admin.products"))
    finally:
        db.close()
    return render_template("admin/product_form.html", categories=categories, product=product,
                           mode="edit", product_id=product_id, images=_product_images(product_id))


@bp.post("/products/<int:product_id>/image/delete")
@admin_required
@csrf_protect
def product_image_delete(product_id):
    # basename() strips any directory component, then we also require the
    # "<product_id>-" prefix that every legitimately uploaded file has --
    # together these stop the filename field being used to delete anything
    # outside this product's own images.
    filename = os.path.basename(request.form.get("filename", ""))
    folder = _products_image_folder()
    if filename and filename.startswith(f"{product_id}-"):
        path = os.path.join(folder, filename)
        if os.path.isfile(path):
            os.remove(path)
            flash("Image removed.", "success")
        else:
            flash("That image was already removed.", "error")
    else:
        flash("Invalid image.", "error")
    return redirect(url_for("admin.product_edit", product_id=product_id))


@bp.post("/products/<int:product_id>/delete")
@admin_required
@csrf_protect
def product_delete(product_id):
    db = get_main_db()
    try:
        try:
            db.execute("DELETE FROM products WHERE id = ?", (product_id,))
            db.commit()
            flash("Product deleted.", "success")
        except Exception:
            db.rollback()
            flash("Cannot delete: this product has existing orders or reviews. "
                 "Set its stock to 0 instead.", "error")
    finally:
        db.close()
    return redirect(url_for("admin.products"))


@bp.route("/categories", methods=["GET", "POST"])
@admin_required
@csrf_protect
def categories():
    db = get_main_db()
    try:
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            if not name:
                flash("Category name is required.", "error")
            else:
                slug = name.lower().replace("&", "and").replace(" ", "-")
                try:
                    db.execute("INSERT INTO categories(name, slug) VALUES (?, ?)", (name, slug))
                    db.commit()
                    flash("Category added.", "success")
                except Exception:
                    flash("That category already exists.", "error")
            return redirect(url_for("admin.categories"))
        rows = db.execute(
            "SELECT c.*, COUNT(p.id) AS product_count FROM categories c "
            "LEFT JOIN products p ON p.category_id = c.id GROUP BY c.id ORDER BY c.name").fetchall()
    finally:
        db.close()
    return render_template("admin/categories.html", items=rows)


@bp.get("/users")
@admin_required
def users():
    db = get_main_db()
    try:
        rows = db.execute(
            "SELECT id, full_name, email, username, role, created_at FROM users ORDER BY id").fetchall()
    finally:
        db.close()
    return render_template("admin/users.html", items=rows)


@bp.get("/orders")
@admin_required
def orders():
    db = get_main_db()
    try:
        rows = db.execute(
            "SELECT o.*, u.username FROM orders o JOIN users u ON u.id = o.user_id "
            "ORDER BY o.id DESC").fetchall()
    finally:
        db.close()
    return render_template("admin/orders.html", items=rows, statuses=VALID_STATUSES)


@bp.post("/orders/<int:order_id>/status")
@admin_required
@csrf_protect
def order_status(order_id):
    status = request.form.get("status", "")
    if status not in VALID_STATUSES:
        flash("Invalid status.", "error")
        return redirect(url_for("admin.orders"))
    db = get_main_db()
    try:
        db.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
        db.commit()
    finally:
        db.close()
    flash("Order status updated.", "success")
    return redirect(url_for("admin.orders"))
