from functools import wraps
from urllib.parse import urlparse

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, url_for)
from flask_login import current_user, login_required, login_user, logout_user

from . import db
from .models import User, utcnow

bp = Blueprint("auth", __name__)

ROLE_LABELS = {"student": "Student", "faculty": "Faculty", "admin": "Administrator"}


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return current_app.login_manager.unauthorized()
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def _safe_next(target):
    if not target:
        return None
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc or not target.startswith("/") or target.startswith("//"):
        return None
    return target


@bp.before_app_request
def force_password_change():
    if current_user.is_authenticated and current_user.must_change_password:
        if request.endpoint not in ("auth.change_password", "auth.logout", "static"):
            return redirect(url_for("auth.change_password"))


@bp.route("/login")
def login():
    """Landing page: pick the sign-in portal."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("login.html", next=request.args.get("next", ""))


@bp.route("/login/<role>", methods=["GET", "POST"])
def login_role(role):
    """Separate sign-in page per role: student, faculty, admin."""
    if role not in ROLE_LABELS:
        abort(404)
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "error")
        elif user.role != role:
            flash(f"That is a {ROLE_LABELS[user.role].lower()} account. "
                  f"Please use the {ROLE_LABELS[user.role]} sign-in page.", "error")
        elif not user.active:
            flash("This account has been deactivated. Contact an administrator.", "error")
        else:
            login_user(user, remember=bool(request.form.get("remember")))
            user.last_login = utcnow()
            db.session.commit()
            nxt = _safe_next(request.form.get("next") or request.args.get("next"))
            return redirect(nxt or url_for("main.dashboard"))
    return render_template("login_role.html", role=role, label=ROLE_LABELS[role])


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Student self-registration. Faculty and admin accounts are created by an admin."""
    if not current_app.config["ALLOW_REGISTRATION"]:
        abort(404)
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        department = request.form.get("department", "").strip()
        error = None
        if not name or not email:
            error = "Name and email are required."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."
        elif User.query.filter_by(email=email).first():
            error = "An account with that email already exists."
        if error:
            flash(error, "error")
        else:
            user = User(name=name, email=email, department=department, role="student")
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Account created. You can sign in now.", "success")
            return redirect(url_for("auth.login_role", role="student"))
    return render_template("register.html")


@bp.route("/account/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current = request.form.get("current", "")
        new = request.form.get("new", "")
        confirm = request.form.get("confirm", "")
        if not current_user.check_password(current):
            flash("Your current password is incorrect.", "error")
        elif len(new) < 8:
            flash("The new password must be at least 8 characters.", "error")
        elif new != confirm:
            flash("The new passwords don't match.", "error")
        elif new == current:
            flash("Choose a password different from the current one.", "error")
        else:
            current_user.set_password(new)
            current_user.must_change_password = False
            db.session.commit()
            flash("Password updated.", "success")
            return redirect(url_for("main.dashboard"))
    return render_template("change_password.html")


@bp.post("/logout")
def logout():
    logout_user()
    flash("Signed out.", "info")
    return redirect(url_for("auth.login"))
