import os, uuid
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, abort
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename
from .extensions import db
from .models import Material, Lecture, Notice

admin_bp = Blueprint("admin", __name__)

def allowed(filename, extensions):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in extensions

def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped

@admin_bp.route("/")
@admin_required
def dashboard():
    return render_template("admin.html",
        material_count=Material.query.count(),
        lecture_count=Lecture.query.count(),
        notice_count=Notice.query.count(),
        materials=Material.query.order_by(Material.uploaded_at.desc()).limit(8).all(),
        lectures=Lecture.query.order_by(Lecture.created_at.desc()).limit(8).all())

@admin_bp.route("/material", methods=["POST"])
@admin_required
def add_material():
    file = request.files.get("file")
    title = request.form.get("title", "").strip()
    if not title or not file or not file.filename:
        flash("शीर्षक आणि फाईल आवश्यक आहे.", "danger"); return redirect(url_for("admin.dashboard"))
    if not allowed(file.filename, current_app.config["ALLOWED_MATERIAL_EXTENSIONS"]):
        flash("या प्रकारची फाईल परवानगीयोग्य नाही.", "danger"); return redirect(url_for("admin.dashboard"))
    name = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], "materials", name))
    db.session.add(Material(title=title, exam=request.form.get("exam", "सर्व परीक्षा"),
        description=request.form.get("description", ""), filename=name))
    db.session.commit()
    flash("अभ्यास साहित्य अपलोड झाले.", "success")
    return redirect(url_for("admin.dashboard"))

@admin_bp.route("/lecture", methods=["POST"])
@admin_required
def add_lecture():
    title = request.form.get("title", "").strip()
    url = request.form.get("video_url", "").strip()
    if not title or not url:
        flash("लेक्चरचे नाव आणि व्हिडिओ/स्ट्रीम URL आवश्यक आहे.", "danger")
    else:
        db.session.add(Lecture(title=title, exam=request.form.get("exam", "सर्व परीक्षा"),
            description=request.form.get("description", ""), video_url=url,
            is_live=request.form.get("is_live") == "on",
            scheduled_at=request.form.get("scheduled_at", "")))
        db.session.commit(); flash("लेक्चर सेव्ह झाले.", "success")
    return redirect(url_for("admin.dashboard"))

@admin_bp.route("/notice", methods=["POST"])
@admin_required
def add_notice():
    title = request.form.get("title", "").strip()
    if title:
        db.session.add(Notice(title=title, body=request.form.get("body", "")))
        db.session.commit(); flash("सूचना प्रकाशित झाली.", "success")
    return redirect(url_for("admin.dashboard"))

@admin_bp.route("/delete/<kind>/<int:item_id>", methods=["POST"])
@admin_required
def delete_item(kind, item_id):
    model = {"material": Material, "lecture": Lecture, "notice": Notice}.get(kind)
    if not model: return redirect(url_for("admin.dashboard"))
    item = model.query.get_or_404(item_id)
    if kind == "material":
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], "materials", item.filename)
        if os.path.exists(path): os.remove(path)
    db.session.delete(item); db.session.commit()
    flash("नोंद हटवली.", "info")
    return redirect(url_for("admin.dashboard"))
