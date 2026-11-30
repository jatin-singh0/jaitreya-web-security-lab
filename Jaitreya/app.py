# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Jaitreya application factory."""
import config
from flask import Flask, Response, render_template, session

import authorship

from csrf import csrf_token
from database import get_main_db
from products.models import discounted_price, get_categories


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=config.SECRET_KEY,
        MAIN_DB=config.MAIN_DB,
        LAB_DB=config.LAB_DB,
        SECURITY_MODE=config.SECURITY_MODE,
        MAX_CONTENT_LENGTH=config.MAX_CONTENT_LENGTH,
    )
    if test_config:
        app.config.update(test_config)
    config.assert_safe_host(config.HOST, app.config["SECURITY_MODE"])
    authorship.assert_attribution(config.BASE_DIR)   # MIT credit must stay intact

    if app.config["SECURITY_MODE"] == "vulnerable":
        # All "main DB" access now goes to a disposable clone, so nothing done
        # while exploiting the demo can ever change the real shop database.
        import sandbox
        if not test_config or "SANDBOX_DB" not in test_config:
            app.config.pop("SANDBOX_DB", None)
        sandbox.prepare(app)

    from admin.routes import bp as admin_bp
    from auth.routes import bp as auth_bp
    from cart.routes import bp as cart_bp, cart_count
    from orders.routes import bp as orders_bp
    from products.routes import bp as shop_bp, product_thumb
    for blueprint in (shop_bp, cart_bp, auth_bp, orders_bp, admin_bp):
        app.register_blueprint(blueprint)
    if app.config["SECURITY_MODE"] == "vulnerable":
        from sandbox import bp as sandbox_bp
        app.register_blueprint(sandbox_bp)

    app.jinja_env.filters["inr"] = lambda v: "\u20b9{:,}".format(int(v))
    app.jinja_env.filters["discount"] = discounted_price
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["product_thumb"] = product_thumb

    @app.context_processor
    def inject_globals():
        db = get_main_db()
        try:
            cats = get_categories(db)
        finally:
            db.close()
        return {
            "author": authorship.author_info(),
            "nav_categories": cats,
            "cart_count": cart_count(),
            "current_username": session.get("username"),
            "current_full_name": session.get("full_name"),
            "current_role": session.get("role"),
            "security_mode": app.config["SECURITY_MODE"],
            "sandbox_auth": session.get("sandbox_auth"),
        }

    @app.after_request
    def add_author_header(resp):
        resp.headers["X-Author"] = authorship.AUTHOR_NAME
        return resp

    @app.route("/humans.txt")
    def humans():
        return Response(authorship.humans_txt(), mimetype="text/plain")

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("404.html"), 404

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("403.html"), 403

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("400.html", description=getattr(e, "description", "")), 400

    return app


if __name__ == "__main__":
    config.assert_safe_host()
    create_app().run(host=config.HOST, port=config.PORT, debug=False)
