import shutil
from datetime import datetime, timedelta, timezone

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, url_for)
from flask_login import current_user
from sqlalchemy import func

from . import db, storage
from .models import ROLES, Resource, User

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
def require_admin():
    if not current_user.is_authenticated:
        return current_app.login_manager.unauthorized()
    if current_user.role != "admin":
        abort(403)


# ---------- user management ----------

@bp.route("/users")
def users():
    q = request.args.get("q", "").strip()
    query = User.query
    if q:
        like = f"%{q}%"
        query = query.filter((User.name.ilike(like)) | (User.email.ilike(like)))
    return render_template("admin/users.html", users=query.order_by(User.created_at.desc()).all(), q=q)


def _read_user_form(user=None):
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    department = request.form.get("department", "").strip()
    role = request.form.get("role", "student")
    password = request.form.get("password", "")
    active = bool(request.form.get("active")) if user else True

    error = None
    if not name or not email:
        error = "Name and email are required."
    elif role not in ROLES:
        error = "Invalid role."
    elif password and len(password) < 8:
        error = "Password must be at least 8 characters."
    elif not user and not password:
        error = "A password is required for new users."
    else:
        clash = User.query.filter_by(email=email).first()
        if clash and (not user or clash.id != user.id):
            error = "Another account already uses that email."
    return dict(name=name, email=email, department=department, role=role,
                password=password, active=active), error


@bp.route("/users/new", methods=["GET", "POST"])
def new_user():
    if request.method == "POST":
        data, error = _read_user_form()
        if error:
            flash(error, "error")
        else:
            user = User(name=data["name"], email=data["email"], department=data["department"],
                        role=data["role"])
            user.set_password(data["password"])
            user.must_change_password = True
            db.session.add(user)
            db.session.commit()
            flash("User created.", "success")
            return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", user=None, roles=ROLES)


@bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
def edit_user(user_id):
    user = db.get_or_404(User, user_id)
    if request.method == "POST":
        data, error = _read_user_form(user)
        if not error and user.id == current_user.id and (data["role"] != "admin" or not data["active"]):
            error = "You can't remove your own admin access or deactivate yourself."
        if error:
            flash(error, "error")
        else:
            user.name, user.email = data["name"], data["email"]
            user.department, user.role, user.active = data["department"], data["role"], data["active"]
            if data["password"]:
                user.set_password(data["password"])
                user.must_change_password = user.id != current_user.id
            db.session.commit()
            flash("User updated.", "success")
            return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", user=user, roles=ROLES)


@bp.post("/users/<int:user_id>/delete")
def delete_user(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("You can't delete your own account.", "error")
    elif user.resources.count():
        flash("This user has uploaded resources. Deactivate the account instead, or delete their files first.", "error")
    else:
        db.session.delete(user)
        db.session.commit()
        flash("User deleted.", "success")
    return redirect(url_for("admin.users"))


# ---------- cloud usage ----------

def _series(cw, namespace, metric, dimensions, stat, period, hours, unit_fmt=None):
    end = datetime.now(timezone.utc)
    resp = cw.get_metric_statistics(
        Namespace=namespace, MetricName=metric, Dimensions=dimensions,
        StartTime=end - timedelta(hours=hours), EndTime=end, Period=period, Statistics=[stat])
    points = sorted(resp["Datapoints"], key=lambda p: p["Timestamp"])
    top = max((p[stat] for p in points), default=0)
    return [{"label": p["Timestamp"].strftime("%d %b %H:%M"), "value": p[stat],
             "pct": round(p[stat] / top * 100, 1) if top else 0} for p in points]


def _cloudwatch():
    """S3 and EC2 metrics from CloudWatch. Needs cloudwatch:GetMetricStatistics on the IAM role."""
    cfg = current_app.config
    result = {"enabled": storage.use_s3(), "error": None, "bucket": cfg["S3_BUCKET"],
              "bucket_bytes": [], "object_count": [], "cpu": []}
    if not result["enabled"]:
        return result
    try:
        cw = storage.aws_client("cloudwatch")
        bucket = [{"Name": "BucketName", "Value": cfg["S3_BUCKET"]}]
        # S3 storage metrics are published once a day
        result["bucket_bytes"] = _series(
            cw, "AWS/S3", "BucketSizeBytes",
            bucket + [{"Name": "StorageType", "Value": "StandardStorage"}], "Average", 86400, 24 * 14)
        result["object_count"] = _series(
            cw, "AWS/S3", "NumberOfObjects",
            bucket + [{"Name": "StorageType", "Value": "AllStorageTypes"}], "Average", 86400, 24 * 14)
        if cfg["CW_EC2_INSTANCE_ID"]:
            result["cpu"] = _series(
                cw, "AWS/EC2", "CPUUtilization",
                [{"Name": "InstanceId", "Value": cfg["CW_EC2_INSTANCE_ID"]}], "Average", 300, 6)
    except Exception as exc:
        current_app.logger.warning("CloudWatch query failed", exc_info=True)
        result["error"] = str(exc)
    return result


@bp.route("/usage")
def usage():
    total_files = db.session.query(func.count(Resource.id)).scalar()
    total_bytes = db.session.query(func.coalesce(func.sum(Resource.size), 0)).scalar()
    total_downloads = db.session.query(func.coalesce(func.sum(Resource.downloads), 0)).scalar()

    by_uploader = (db.session.query(User.name, func.count(Resource.id), func.coalesce(func.sum(Resource.size), 0))
                   .join(Resource, Resource.uploader_id == User.id)
                   .group_by(User.id, User.name)
                   .order_by(func.sum(Resource.size).desc()).limit(10).all())
    top_downloads = Resource.query.order_by(Resource.downloads.desc()).limit(5).all()
    users_by_role = dict(db.session.query(User.role, func.count(User.id)).group_by(User.role).all())

    disk = shutil.disk_usage(current_app.instance_path)
    return render_template("admin/usage.html", total_files=total_files, total_bytes=total_bytes,
                           total_downloads=total_downloads, by_uploader=by_uploader,
                           top_downloads=top_downloads, users_by_role=users_by_role,
                           disk=disk, cloud=_cloudwatch())
