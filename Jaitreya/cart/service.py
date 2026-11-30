# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Cart storage: a session dict for guests, the cart_items table for logged-in
users (so their cart persists across visits/devices). Both paths share the
same stock caps so behaviour is identical either way."""
from flask import session

from database import get_main_db
from products.models import discounted_price

MAX_PER_ITEM = 10


def _cap(stock):
    return max(0, min(stock, MAX_PER_ITEM))


# ---- guest (session) cart -------------------------------------------------

def _session_cart():
    return dict(session.get("cart", {}))


def _session_count():
    return sum(session.get("cart", {}).values())


def _session_add(product, qty):
    cart = _session_cart()
    have = cart.get(str(product["id"]), 0)
    limit = _cap(product["stock"])
    if have >= limit:
        return False, have
    cart[str(product["id"])] = min(have + qty, limit)
    session["cart"] = cart
    return True, cart[str(product["id"])]


def _session_lines(db):
    cart = session.get("cart", {})
    if not cart:
        return []
    marks = ",".join("?" * len(cart))
    rows = db.execute(
        "SELECT p.*, c.slug AS category_slug FROM products p "
        f"JOIN categories c ON c.id = p.category_id WHERE p.id IN ({marks})",
        [int(k) for k in cart]).fetchall()
    return [{"product_id": p["id"], "p": p, "qty": cart[str(p["id"])]} for p in rows]


def _session_update(product_id, qty):
    cart = _session_cart()
    key = str(product_id)
    if key not in cart:
        return False
    if qty <= 0:
        cart.pop(key)
    else:
        cart[key] = qty
    session["cart"] = cart
    return True


def _session_remove(product_id):
    cart = _session_cart()
    if cart.pop(str(product_id), None) is None:
        return False
    session["cart"] = cart
    return True


def _session_clear():
    session.pop("cart", None)


# ---- logged-in (database) cart --------------------------------------------

def _db_add(db, user_id, product, qty):
    row = db.execute("SELECT quantity FROM cart_items WHERE user_id=? AND product_id=?",
                     (user_id, product["id"])).fetchone()
    have = row["quantity"] if row else 0
    limit = _cap(product["stock"])
    if have >= limit:
        return False, have
    new_qty = min(have + qty, limit)
    if row:
        db.execute("UPDATE cart_items SET quantity=? WHERE user_id=? AND product_id=?",
                   (new_qty, user_id, product["id"]))
    else:
        db.execute("INSERT INTO cart_items(user_id, product_id, quantity) VALUES (?,?,?)",
                   (user_id, product["id"], new_qty))
    db.commit()
    return True, new_qty


def _db_lines(db, user_id):
    rows = db.execute(
        "SELECT ci.product_id, ci.quantity AS qty, p.*, c.slug AS category_slug "
        "FROM cart_items ci JOIN products p ON p.id = ci.product_id "
        "JOIN categories c ON c.id = p.category_id WHERE ci.user_id = ? ORDER BY ci.id",
        (user_id,)).fetchall()
    return [{"product_id": r["product_id"], "p": r, "qty": r["qty"]} for r in rows]


def _db_update(db, user_id, product_id, qty):
    if qty <= 0:
        cur = db.execute("DELETE FROM cart_items WHERE user_id=? AND product_id=?",
                         (user_id, product_id))
    else:
        cur = db.execute("UPDATE cart_items SET quantity=? WHERE user_id=? AND product_id=?",
                         (qty, user_id, product_id))
    db.commit()
    return cur.rowcount > 0


def _db_remove(db, user_id, product_id):
    cur = db.execute("DELETE FROM cart_items WHERE user_id=? AND product_id=?",
                     (user_id, product_id))
    db.commit()
    return cur.rowcount > 0


def _db_clear(db, user_id):
    db.execute("DELETE FROM cart_items WHERE user_id=?", (user_id,))
    db.commit()


def _db_count(db, user_id):
    return db.execute("SELECT COALESCE(SUM(quantity),0) FROM cart_items WHERE user_id=?",
                      (user_id,)).fetchone()[0]


# ---- public API -------------------------------------------------------------

def count(user_id):
    if not user_id:
        return _session_count()
    db = get_main_db()
    try:
        return _db_count(db, user_id)
    finally:
        db.close()


def add(user_id, product, qty):
    if not user_id:
        return _session_add(product, qty)
    db = get_main_db()
    try:
        return _db_add(db, user_id, product, qty)
    finally:
        db.close()


def lines_and_total(user_id):
    db = get_main_db()
    try:
        raw = _db_lines(db, user_id) if user_id else _session_lines(db)
    finally:
        db.close()
    lines, total = [], 0
    for item in raw:
        p = item["p"]
        unit = discounted_price(p["price"], p["discount_percent"])
        sub = unit * item["qty"]
        lines.append({"p": p, "qty": item["qty"], "unit": unit, "sub": sub})
        total += sub
    return lines, total


def update(user_id, product_id, qty):
    if not user_id:
        return _session_update(product_id, qty)
    db = get_main_db()
    try:
        return _db_update(db, user_id, product_id, qty)
    finally:
        db.close()


def remove(user_id, product_id):
    if not user_id:
        return _session_remove(product_id)
    db = get_main_db()
    try:
        return _db_remove(db, user_id, product_id)
    finally:
        db.close()


def clear(user_id):
    if not user_id:
        _session_clear()
        return
    db = get_main_db()
    try:
        _db_clear(db, user_id)
    finally:
        db.close()


def merge_session_into_db(user_id):
    """Called right after a real login: fold any guest-session cart into the
    user's persisted cart, respecting stock caps, then clear the session copy."""
    cart = session.get("cart", {})
    if not cart:
        return
    db = get_main_db()
    try:
        for pid, qty in cart.items():
            product = db.execute("SELECT * FROM products WHERE id = ?", (int(pid),)).fetchone()
            if product:
                _db_add(db, user_id, product, qty)
    finally:
        db.close()
    _session_clear()
