from flask import Blueprint, render_template, abort, request
from .exams import EXAM_CARDS
from .models import Ebook, Material, Lecture, Notice, PublicPost
from .storage import serve_upload

main_bp = Blueprint("main", __name__)

@main_bp.route("/")
def home():
    live = Lecture.query.filter_by(is_live=True).order_by(Lecture.created_at.desc()).all()
    lectures = Lecture.query.filter_by(is_live=False).order_by(Lecture.created_at.desc()).limit(6).all()
    materials = Material.query.order_by(Material.uploaded_at.desc()).limit(6).all()
    notices = Notice.query.order_by(Notice.created_at.desc()).limit(4).all()
    affairs = PublicPost.query.filter_by(post_type="affairs").order_by(PublicPost.created_at.desc()).limit(6).all()
    advertisements = PublicPost.query.filter_by(post_type="advertisement").order_by(PublicPost.created_at.desc()).limit(6).all()
    return render_template("home.html", live=live, lectures=lectures, materials=materials, notices=notices, affairs=affairs, advertisements=advertisements)

@main_bp.route("/exams")
def exams():
    return render_template("exams.html", exam_cards=EXAM_CARDS)

@main_bp.route("/contact")
def contact():
    return render_template("contact.html")

@main_bp.route("/study-material")
def study_material():
    exam = request.args.get("exam", "").strip()
    query = Material.query
    if exam:
        query = query.filter(Material.exam == exam)
    return render_template("materials.html", materials=query.order_by(Material.uploaded_at.desc()).all(), selected=exam)

@main_bp.route("/ebooks")
def ebooks():
    items = Ebook.query.order_by(Ebook.uploaded_at.desc()).all()
    return render_template("ebooks.html", ebooks=items)

@main_bp.route("/ebooks/<int:ebook_id>")
def open_ebook(ebook_id):
    ebook = Ebook.query.get_or_404(ebook_id)
    return serve_upload("ebooks", ebook.filename)

@main_bp.route("/lectures")
def lectures():
    return render_template("lectures.html", lectures=Lecture.query.order_by(Lecture.created_at.desc()).all())

@main_bp.route("/notices")
def notices():
    return render_template("notices.html", notices=Notice.query.order_by(Notice.created_at.desc()).all())

@main_bp.route("/current-affairs")
def current_affairs():
    affairs = PublicPost.query.filter_by(post_type="affairs").order_by(PublicPost.created_at.desc()).all()
    return render_template("current_affairs.html", affairs=affairs)

@main_bp.route("/advertisements")
def advertisements():
    advertisements = PublicPost.query.filter_by(post_type="advertisement").order_by(PublicPost.created_at.desc()).all()
    return render_template("advertisements.html", advertisements=advertisements)

@main_bp.route("/public-image/<path:filename>")
def public_image(filename):
    return serve_upload("public-images", filename)

@main_bp.route("/public-document/<path:filename>")
def public_document(filename):
    return serve_upload("public-documents", filename)

@main_bp.route("/download/<int:material_id>")
def download_material(material_id):
    """Serve free study material to every visitor without requiring an account."""
    item = Material.query.get_or_404(material_id)
    # Inline delivery lets browsers preview PDFs instead of forcing a download.
    return serve_upload("materials", item.filename)
