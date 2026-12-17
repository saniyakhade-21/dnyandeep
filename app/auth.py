import re

from flask import Blueprint, current_app, jsonify, render_template, request, redirect, url_for, flash, abort, session
from flask_login import current_user, login_user, logout_user, login_required
from firebase_admin import auth as firebase_admin_auth
from firebase_admin.exceptions import FirebaseError
from .extensions import db
from .firebase_auth import FirebaseAuthNotConfigured, verify_firebase_id_token
from .models import Student, User

auth_bp = Blueprint("auth", __name__)

def authenticated_landing_url():
    if current_user.is_admin:
        return url_for("admin.dashboard")
    return url_for("auth.student_dashboard")

def firebase_web_config():
    return {
        "apiKey": current_app.config["FIREBASE_API_KEY"],
        "authDomain": current_app.config["FIREBASE_AUTH_DOMAIN"],
        "projectId": current_app.config["FIREBASE_PROJECT_ID"],
        "appId": current_app.config["FIREBASE_APP_ID"],
    }

@auth_bp.route("/portal")
def portal():
    if current_user.is_authenticated:
        return redirect(authenticated_landing_url())
    return render_template("portal.html")

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(authenticated_landing_url())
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
    if not current_user.is_admin:
        abort(403)
    logout_user()
    flash("तुम्ही लॉगआउट झाला आहात.", "info")
    return redirect(url_for("main.home"))

@auth_bp.route("/student-login")
def student_login():
    if current_user.is_authenticated:
        return redirect(authenticated_landing_url())
    config = firebase_web_config()
    firebase_configured = all(config.values()) and bool(
        current_app.config["FIREBASE_SERVICE_ACCOUNT_JSON"]
    )
    return render_template(
        "student_login.html",
        firebase_config=config,
        firebase_configured=firebase_configured,
    )

@auth_bp.route("/student-session", methods=["POST"])
def student_session():
    payload = request.get_json(silent=True)
    id_token = payload.get("id_token") if isinstance(payload, dict) else None
    if not isinstance(id_token, str) or not id_token or len(id_token) > 10000:
        return jsonify(error="Invalid sign-in request."), 400

    try:
        claims = verify_firebase_id_token(id_token)
    except FirebaseAuthNotConfigured:
        current_app.logger.error("Firebase student authentication is not configured.")
        return jsonify(error="Student login is not configured yet. Please contact the administrator."), 503
    except (
        firebase_admin_auth.InvalidIdTokenError,
        firebase_admin_auth.ExpiredIdTokenError,
        firebase_admin_auth.RevokedIdTokenError,
        firebase_admin_auth.UserDisabledError,
        ValueError,
    ):
        return jsonify(error="Your sign-in expired. Please sign in again."), 401
    except FirebaseError:
        current_app.logger.exception("Firebase student token verification failed.")
        return jsonify(error="Student sign-in is temporarily unavailable."), 503

    firebase_claims = claims.get("firebase")
    provider = (
        firebase_claims.get("sign_in_provider")
        if isinstance(firebase_claims, dict)
        else None
    )
    if provider not in {"password", "google.com", "phone"}:
        return jsonify(error="This sign-in method is not enabled for students."), 403
    if provider in {"password", "google.com"} and claims.get("email_verified") is not True:
        return jsonify(error="Please verify your email address before signing in."), 403

    uid = claims.get("uid")
    email = claims.get("email")
    phone_number = claims.get("phone_number")
    if not isinstance(uid, str) or not uid:
        return jsonify(error="Firebase did not return a valid student profile."), 401

    if provider == "phone":
        if (
            not isinstance(phone_number, str)
            or re.fullmatch(r"\+[1-9]\d{1,14}", phone_number) is None
        ):
            return jsonify(error="Firebase did not return a valid mobile number."), 401
    elif not isinstance(email, str) or not email:
        return jsonify(error="Firebase did not return a valid student profile."), 401

    student = db.session.get(Student, uid)
    if student is None:
        student = Student(uid=uid)
        db.session.add(student)
    if isinstance(email, str) and email:
        student.email = email.strip().lower()
    if provider == "phone":
        student.phone_number = phone_number
    student.display_name = (claims.get("name") or "").strip()[:160]
    db.session.commit()

    login_user(student, remember=False, fresh=True)
    session.permanent = True
    return jsonify(redirect_url=url_for("auth.student_dashboard"))

@auth_bp.route("/student")
@login_required
def student_dashboard():
    if not current_user.is_student:
        abort(403)
    return render_template(
        "student_dashboard.html",
        student=current_user,
        firebase_config=firebase_web_config(),
    )

@auth_bp.route("/student-logout", methods=["POST"])
@login_required
def student_logout():
    if not current_user.is_student:
        abort(403)
    logout_user()
    return redirect(url_for("main.home"))
