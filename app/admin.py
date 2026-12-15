import os, uuid
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, abort
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename
from urllib.parse import urlsplit
from .extensions import db
from .exams import EXAM_OPTIONS
from .models import Ebook, Material, Lecture, Notice, PublicPost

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
        exam_options=EXAM_OPTIONS,
        material_count=Material.query.count(),
        lecture_count=Lecture.query.count(),
        notice_count=Notice.query.count(),
        ebook_count=Ebook.query.count(),
        affairs_count=PublicPost.query.filter_by(post_type="affairs").count(),
        advertisement_count=PublicPost.query.filter_by(post_type="advertisement").count(),
        materials=Material.query.order_by(Material.uploaded_at.desc()).all(),
        ebooks=Ebook.query.order_by(Ebook.uploaded_at.desc()).all(),
        lectures=Lecture.query.order_by(Lecture.created_at.desc()).all(),
        notices=Notice.query.order_by(Notice.created_at.desc()).all(),
        affairs=PublicPost.query.filter_by(post_type="affairs").order_by(PublicPost.created_at.desc()).all(),
        advertisements=PublicPost.query.filter_by(post_type="advertisement").order_by(PublicPost.created_at.desc()).all())

@admin_bp.route("/material", methods=["POST"])
@admin_required
def add_material():
    file = request.files.get("file")
    title = request.form.get("title", "").strip()
    exam = request.form.get("exam", "").strip()
    if not title or not exam or not file or not file.filename:
        flash("शीर्षक, विशिष्ट परीक्षा आणि फाईल आवश्यक आहे.", "danger"); return redirect(url_for("admin.dashboard"))
    if exam not in EXAM_OPTIONS:
        flash("कृपया यादीतून योग्य परीक्षा निवडा.", "danger"); return redirect(url_for("admin.dashboard"))
    if not allowed(file.filename, current_app.config["ALLOWED_MATERIAL_EXTENSIONS"]):
        flash("या प्रकारची फाईल परवानगीयोग्य नाही.", "danger"); return redirect(url_for("admin.dashboard"))
    name = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], "materials", name))
    db.session.add(Material(title=title, exam=exam,
        description=request.form.get("description", ""), filename=name))
    db.session.commit()
    flash("अभ्यास साहित्य अपलोड झाले.", "success")
    return redirect(url_for("admin.dashboard"))

@admin_bp.route("/ebook", methods=["POST"])
@admin_required
def add_ebook():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    file = request.files.get("file")
    if not title or not description or not file or not file.filename:
        flash("ई-बुकचे शीर्षक, माहिती आणि PDF आवश्यक आहे.", "danger")
        return redirect(url_for("admin.dashboard"))
    if not allowed(file.filename, current_app.config["ALLOWED_EBOOK_EXTENSIONS"]):
        flash("ई-बुकसाठी फक्त PDF फाईल अपलोड करा.", "danger")
        return redirect(url_for("admin.dashboard"))

    filename = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], "ebooks", filename))
    db.session.add(Ebook(title=title, description=description, filename=filename))
    db.session.commit()
    flash("ई-बुक प्रकाशित झाले.", "success")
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

@admin_bp.route("/public-post", methods=["POST"])
@admin_required
def add_public_post():
    title = request.form.get("title", "").strip()
    post_type = request.form.get("post_type", "")
    external_url = request.form.get("external_url", "").strip()
    image = request.files.get("image")
    document = request.files.get("document")
    if not title or post_type not in {"affairs", "advertisement"}:
        flash("शीर्षक आणि माहितीचा प्रकार आवश्यक आहे.", "danger")
        return redirect(url_for("admin.dashboard"))
    if external_url:
        try:
            parsed_url = urlsplit(external_url)
            hostname = parsed_url.hostname
        except ValueError:
            parsed_url = None
            hostname = None
        if (
            len(external_url) > 2048
            or parsed_url is None
            or parsed_url.scheme.lower() not in {"http", "https"}
            or not hostname
            or parsed_url.username is not None
            or parsed_url.password is not None
        ):
            flash("अधिकृत वेबसाइटसाठी योग्य http किंवा https URL द्या.", "danger")
            return redirect(url_for("admin.dashboard"))

    image_filename = ""
    document_filename = ""
    if image and image.filename and not allowed(image.filename, current_app.config["ALLOWED_IMAGE_EXTENSIONS"]):
        flash("फक्त JPG, PNG, WEBP किंवा GIF प्रतिमा परवानगीयोग्य आहेत.", "danger")
        return redirect(url_for("admin.dashboard"))
    if document and document.filename and not allowed(document.filename, current_app.config["ALLOWED_PUBLIC_DOCUMENT_EXTENSIONS"]):
        flash("फक्त PDF दस्तऐवज अपलोड करा.", "danger")
        return redirect(url_for("admin.dashboard"))

    if image and image.filename:
        image_filename = f"{uuid.uuid4().hex}_{secure_filename(image.filename)}"
        image.save(os.path.join(current_app.config["UPLOAD_FOLDER"], "public-images", image_filename))
    if document and document.filename:
        document_filename = f"{uuid.uuid4().hex}_{secure_filename(document.filename)}"
        document.save(os.path.join(current_app.config["UPLOAD_FOLDER"], "public-documents", document_filename))

    db.session.add(PublicPost(
        post_type=post_type,
        title=title,
        body=request.form.get("body", "").strip(),
        image_filename=image_filename,
        document_filename=document_filename,
        external_url=external_url,
    ))
    db.session.commit()
    flash("दैनिक घडामोडी किंवा जाहिरात प्रकाशित झाली.", "success")
    return redirect(url_for("admin.dashboard"))

@admin_bp.route("/delete/<kind>/<int:item_id>", methods=["POST"])
@admin_required
def delete_item(kind, item_id):
    model = {"material": Material, "ebook": Ebook, "lecture": Lecture, "notice": Notice, "affairs": PublicPost, "advertisement": PublicPost}.get(kind)
    if not model: return redirect(url_for("admin.dashboard"))
    item = model.query.get_or_404(item_id)
    if kind in {"affairs", "advertisement"} and item.post_type not in {kind}:
        abort(404)
    if kind == "material":
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], "materials", item.filename)
        if os.path.exists(path): os.remove(path)
    if kind == "ebook":
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], "ebooks", item.filename)
        if os.path.exists(path): os.remove(path)
    if kind in {"affairs", "advertisement"} and item.image_filename:
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], "public-images", item.image_filename)
        if os.path.exists(path): os.remove(path)
    if kind in {"affairs", "advertisement"} and item.document_filename:
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], "public-documents", item.document_filename)
        if os.path.exists(path): os.remove(path)
    db.session.delete(item); db.session.commit()
    flash("नोंद हटवली.", "info")
    return redirect(url_for("admin.dashboard"))
