from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required
from .models import User

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form.get("username", "").strip()).first()
        if user and user.check_password(request.form.get("password", "")):
            login_user(user)
            flash("यशस्वी लॉगिन!", "success")
            return redirect(url_for("admin.dashboard"))
        flash("वापरकर्तानाव किंवा पासवर्ड चुकीचा आहे.", "danger")
    return render_template("login.html")

@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("तुम्ही लॉगआउट झाला आहात.", "info")
    return redirect(url_for("main.home"))
