from flask import Blueprint, render_template, send_from_directory, current_app, abort
from .models import Material, Lecture, Notice

main_bp = Blueprint("main", __name__)

@main_bp.route("/")
def home():
    live = Lecture.query.filter_by(is_live=True).order_by(Lecture.created_at.desc()).all()
    lectures = Lecture.query.filter_by(is_live=False).order_by(Lecture.created_at.desc()).limit(6).all()
    materials = Material.query.order_by(Material.uploaded_at.desc()).limit(6).all()
    notices = Notice.query.order_by(Notice.created_at.desc()).limit(4).all()
    return render_template("home.html", live=live, lectures=lectures, materials=materials, notices=notices)

@main_bp.route("/exams")
def exams():
    return render_template("exams.html")

@main_bp.route("/study-material")
def study_material():
    exam = __import__("flask").request.args.get("exam", "")
    query = Material.query
    if exam: query = query.filter(Material.exam == exam)
    return render_template("materials.html", materials=query.order_by(Material.uploaded_at.desc()).all(), selected=exam)

@main_bp.route("/lectures")
def lectures():
    return render_template("lectures.html", lectures=Lecture.query.order_by(Lecture.created_at.desc()).all())

@main_bp.route("/notices")
def notices():
    return render_template("notices.html", notices=Notice.query.order_by(Notice.created_at.desc()).all())

@main_bp.route("/download/<int:material_id>")
def download_material(material_id):
    item = Material.query.get_or_404(material_id)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"] + "/materials", item.filename, as_attachment=True)
