import os

import click
from flask import Flask, render_template
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


def filesize(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object("app.config.Config")
    if config:
        app.config.update(config)
    os.makedirs(app.instance_path, exist_ok=True)

    # Behind an ALB / Elastic Beanstalk nginx, trust one proxy hop
    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"

    from .auth import bp as auth_bp
    from .main import bp as main_bp
    from .admin import bp as admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp)

    app.jinja_env.filters["filesize"] = filesize

    for code, msg in ((403, "You don't have permission to view this page."),
                      (404, "That page could not be found."),
                      (413, "That file is too large.")):
        app.register_error_handler(
            code, lambda e, code=code, msg=msg: (render_template("error.html", code=code, message=msg), code)
        )

    register_cli(app)

    with app.app_context():
        try:
            db.create_all()
        except Exception:  # another worker may have created the tables first
            app.logger.warning("db.create_all() skipped", exc_info=True)
        bootstrap_admin(app)

    return app


DEFAULT_ADMIN_EMAIL = "admin@portal.local"
DEFAULT_ADMIN_PASSWORD = "FacultyAdmin#2026"


def bootstrap_admin(app):
    """Create the built-in admin on first start if no admin exists.

    Uses ADMIN_EMAIL / ADMIN_PASSWORD when set, otherwise the documented default
    account, which must change its password at first sign-in.
    """
    from .models import User

    custom_password = os.environ.get("ADMIN_PASSWORD", "")
    email = (os.environ.get("ADMIN_EMAIL", "").strip().lower() or DEFAULT_ADMIN_EMAIL)
    password = custom_password or DEFAULT_ADMIN_PASSWORD
    try:
        if User.query.filter_by(role="admin").first():
            return
        user = User(name=os.environ.get("ADMIN_NAME", "Administrator"), email=email, role="admin",
                    must_change_password=not custom_password)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        app.logger.info("Built-in admin created: %s", email)
    except Exception:
        db.session.rollback()
        app.logger.warning("Admin bootstrap skipped", exc_info=True)


def register_cli(app):
    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.option("--name", prompt=True)
    @click.password_option()
    def create_admin(email, name, password):
        """Create an admin user."""
        from .models import User

        email = email.strip().lower()
        if User.query.filter_by(email=email).first():
            raise click.ClickException("A user with that email already exists.")
        user = User(name=name, email=email, role="admin")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Admin {email} created.")
