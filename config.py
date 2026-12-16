import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _normalize_database_url(database_url):
    for prefix in ("postgres://", "postgresql://"):
        if database_url.startswith(prefix):
            return "postgresql+psycopg2://" + database_url[len(prefix):]
    return database_url


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-before-deployment")
    database_url = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'gyandeep.db'}")
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(database_url)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 500 * 1024 * 1024  # 500 MB upload cap; tune for your hosting
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "uploads"))
    STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local").lower()
    SUPABASE_URL = os.getenv("SUPABASE_URL", "")
    SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    SUPABASE_STORAGE_BUCKET = os.getenv("SUPABASE_STORAGE_BUCKET", "admin-content")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = 43200
    FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "dnyandeep-e7da0")
    FIREBASE_AUTH_DOMAIN = os.getenv(
        "FIREBASE_AUTH_DOMAIN", f"{FIREBASE_PROJECT_ID}.firebaseapp.com"
    )
    FIREBASE_API_KEY = os.getenv("FIREBASE_API_KEY", "")
    FIREBASE_APP_ID = os.getenv("FIREBASE_APP_ID", "")
    FIREBASE_SERVICE_ACCOUNT_JSON = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "")
    ALLOWED_MATERIAL_EXTENSIONS = {"pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "zip", "txt"}
    ALLOWED_EBOOK_EXTENSIONS = {"pdf"}
    ALLOWED_VIDEO_EXTENSIONS = {"mp4", "webm", "mov"}
    ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}
    ALLOWED_PUBLIC_DOCUMENT_EXTENSIONS = {"pdf"}
