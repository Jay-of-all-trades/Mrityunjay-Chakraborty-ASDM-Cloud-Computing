import os

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, url_for)
from flask_login import current_user, login_required
from sqlalchemy import or_
from werkzeug.utils import secure_filename

from . import db, storage
from .auth import roles_required
from .models import Resource

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("auth.login"))


@bp.route("/health")
def health():
    """Target for ALB / Elastic Beanstalk health checks."""
    return jsonify(status="ok")


@bp.route("/dashboard")
@login_required
def dashboard():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    mine = request.args.get("mine") == "1" and current_user.can_upload
    page = request.args.get("page", 1, type=int)

    query = Resource.query
    if mine:
        query = query.filter_by(uploader_id=current_user.id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Resource.title.ilike(like),
                                 Resource.description.ilike(like),
                                 Resource.original_name.ilike(like)))
    if category:
        query = query.filter_by(category=category)

    pagination = query.order_by(Resource.created_at.desc()).paginate(page=page, per_page=12, error_out=False)
    categories = [c for (c,) in db.session.query(Resource.category)
                  .filter(Resource.category != "").distinct().order_by(Resource.category)]
    return render_template("dashboard.html", pagination=pagination, q=q,
                           category=category, categories=categories, mine=mine)


def _allowed(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in current_app.config["ALLOWED_EXTENSIONS"]


@bp.route("/upload", methods=["GET", "POST"])
@roles_required("faculty", "admin")
def upload():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "").strip()
        file = request.files.get("file")

        if not title:
            flash("Please give the resource a title.", "error")
        elif not file or not file.filename:
            flash("Please choose a file to upload.", "error")
        elif not _allowed(file.filename):
            allowed = ", ".join(sorted(current_app.config["ALLOWED_EXTENSIONS"]))
            flash(f"That file type isn't allowed. Allowed: {allowed}.", "error")
        else:
            safe_name = secure_filename(file.filename) or "file"
            key, size = storage.save(file, safe_name)
            resource = Resource(title=title, description=description, category=category,
                                original_name=safe_name, storage_key=key,
                                content_type=file.mimetype or "", size=size,
                                uploader_id=current_user.id)
            try:
                db.session.add(resource)
                db.session.commit()
            except Exception:
                db.session.rollback()
                storage.delete(key)
                current_app.logger.exception("Upload failed")
                flash("Something went wrong saving that resource.", "error")
            else:
                flash("Resource uploaded.", "success")
                return redirect(url_for("main.dashboard"))
    max_mb = current_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
    return render_template("upload.html", max_mb=max_mb)


@bp.route("/resources/<int:resource_id>/download")
@login_required
def download(resource_id):
    resource = db.get_or_404(Resource, resource_id)
    resource.downloads = (resource.downloads or 0) + 1
    db.session.commit()
    return storage.download_response(resource)


@bp.post("/resources/<int:resource_id>/delete")
@login_required
def delete(resource_id):
    resource = db.get_or_404(Resource, resource_id)
    if current_user.role != "admin" and resource.uploader_id != current_user.id:
        abort(403)
    storage.delete(resource.storage_key)
    db.session.delete(resource)
    db.session.commit()
    flash("Resource deleted.", "success")
    return redirect(request.referrer or url_for("main.dashboard"))
