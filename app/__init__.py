import os
from flask import Flask
from sqlalchemy import inspect, text
from .extensions import db, login_manager, csrf
from .models import AdminCredentialReset, User

def initialize_admin_account(app):
    username = os.getenv("ADMIN_USERNAME")
    password = os.getenv("ADMIN_PASSWORD")
    reset_requested = os.getenv("RESET_ADMIN_CREDENTIALS_ONCE", "").lower() == "true"

    if reset_requested:
        if not username or not password:
            raise RuntimeError(
                "RESET_ADMIN_CREDENTIALS_ONCE requires ADMIN_USERNAME and ADMIN_PASSWORD."
            )
        if db.session.get(AdminCredentialReset, 1) is None:
            user = User.query.filter_by(username=username).first()
            if user is None:
                user = User.query.order_by(User.id).first()
            if user is None:
                user = User(username=username)
                db.session.add(user)
            else:
                user.username = username
            user.set_password(password)
            db.session.add(AdminCredentialReset(id=1))
            db.session.commit()
            app.logger.warning("One-time admin credentials reset completed.")
        return

    username = username or "admin"
    password = password or "ChangeMe123!"
    if not User.query.filter_by(username=username).first():
        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

def migrate_public_post_documents():
    columns = {column["name"] for column in inspect(db.engine).get_columns("public_post")}
    if "document_filename" not in columns:
        db.session.execute(
            text(
                "ALTER TABLE public_post "
                "ADD COLUMN document_filename VARCHAR(255) NOT NULL DEFAULT ''"
            )
        )
        db.session.commit()
        columns.add("document_filename")
    if "external_url" not in columns:
        db.session.execute(
            text(
                "ALTER TABLE public_post "
                "ADD COLUMN external_url VARCHAR(2048) NOT NULL DEFAULT ''"
            )
        )
        db.session.commit()

def create_app():
    app = Flask(__name__)
    app.config.from_object("config.Config")
    if app.config["STORAGE_BACKEND"] not in {"local", "supabase"}:
        raise RuntimeError("STORAGE_BACKEND must be either 'local' or 'supabase'.")
    if app.config["STORAGE_BACKEND"] == "supabase" and not all(
        (
            app.config["SUPABASE_URL"],
            app.config["SUPABASE_SERVICE_ROLE_KEY"],
            app.config["SUPABASE_STORAGE_BUCKET"],
        )
    ):
        raise RuntimeError(
            "Supabase storage requires SUPABASE_URL, "
            "SUPABASE_SERVICE_ROLE_KEY, and SUPABASE_STORAGE_BUCKET."
        )
    os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], "materials"), exist_ok=True)
    os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], "ebooks"), exist_ok=True)
    os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], "videos"), exist_ok=True)
    os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], "public-images"), exist_ok=True)
    os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], "public-documents"), exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from .routes import main_bp
    from .auth import auth_bp
    from .admin import admin_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/account")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    with app.app_context():
        db.create_all()
        migrate_public_post_documents()
        initialize_admin_account(app)
    return app
