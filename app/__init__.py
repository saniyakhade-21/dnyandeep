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

def migrate_student_phone_auth():
    inspector = inspect(db.engine)
    columns = {column["name"]: column for column in inspector.get_columns("student")}
    if not columns["email"]["nullable"]:
        if db.engine.dialect.name == "sqlite":
            db.session.execute(
                text(
                    "CREATE TABLE student_new ("
                    "uid VARCHAR(128) NOT NULL PRIMARY KEY, "
                    "email VARCHAR(254), "
                    "phone_number VARCHAR(20), "
                    "password_hash VARCHAR(255), "
                    "display_name VARCHAR(160) NOT NULL DEFAULT '', "
                    "created_at DATETIME, "
                    "last_login_at DATETIME, "
                    "UNIQUE(email))"
                )
            )
            old_phone_column = (
                "phone_number" if "phone_number" in columns else "NULL"
            )
            db.session.execute(
                text(
                    "INSERT INTO student_new "
                    "(uid, email, phone_number, password_hash, display_name, created_at, last_login_at) "
                    "SELECT uid, email, "
                    f"{old_phone_column}, "
                    "NULL, "
                    "display_name, created_at, last_login_at FROM student"
                )
            )
            db.session.execute(text("DROP TABLE student"))
            db.session.execute(text("ALTER TABLE student_new RENAME TO student"))
            db.session.commit()
        elif db.engine.dialect.name == "postgresql":
            db.session.execute(text("ALTER TABLE student ALTER COLUMN email DROP NOT NULL"))
            if "phone_number" not in columns:
                db.session.execute(
                    text("ALTER TABLE student ADD COLUMN phone_number VARCHAR(20)")
                )
            if "password_hash" not in columns:
                db.session.execute(
                    text("ALTER TABLE student ADD COLUMN password_hash VARCHAR(255)")
                )
            db.session.commit()
        else:
            raise RuntimeError(
                f"Student phone authentication migration is unsupported for {db.engine.dialect.name}."
            )
    else:
        if "phone_number" not in columns:
            db.session.execute(
                text("ALTER TABLE student ADD COLUMN phone_number VARCHAR(20)")
            )
        if "password_hash" not in columns:
            db.session.execute(
                text("ALTER TABLE student ADD COLUMN password_hash VARCHAR(255)")
            )
        db.session.commit()

    db.session.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_student_phone_number "
            "ON student (phone_number)"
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
        migrate_student_phone_auth()
        initialize_admin_account(app)
    return app
