from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db, login_manager

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def is_admin(self):
        return True

    @property
    def is_student(self):
        return False

    def set_password(self, password): self.password_hash = generate_password_hash(password)
    def check_password(self, password): return check_password_hash(self.password_hash, password)

class Student(UserMixin, db.Model):
    uid = db.Column(db.String(128), primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=True)
    phone_number = db.Column(db.String(20), nullable=True)
    password_hash = db.Column(db.String(255), nullable=True)
    display_name = db.Column(db.String(160), nullable=False, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (
        db.Index("uq_student_phone_number", "phone_number", unique=True),
    )

    @property
    def is_admin(self):
        return False

    @property
    def is_student(self):
        return True

    def get_id(self):
        return f"student:{self.uid}"

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return bool(self.password_hash) and check_password_hash(self.password_hash, password)

class Material(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    exam = db.Column(db.String(100), nullable=False, default="सर्व परीक्षा")
    description = db.Column(db.Text, default="")
    filename = db.Column(db.String(255), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

class Ebook(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    filename = db.Column(db.String(255), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

class Lecture(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    exam = db.Column(db.String(100), nullable=False, default="सर्व परीक्षा")
    description = db.Column(db.Text, default="")
    video_url = db.Column(db.String(600), nullable=False)
    is_live = db.Column(db.Boolean, default=False)
    scheduled_at = db.Column(db.String(80), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Notice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    body = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AdminCredentialReset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    completed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

class PublicPost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    post_type = db.Column(db.String(30), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    body = db.Column(db.Text, default="")
    image_filename = db.Column(db.String(255), nullable=False, default="")
    document_filename = db.Column(db.String(255), nullable=False, default="")
    external_url = db.Column(db.String(2048), nullable=False, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    if user_id.startswith("student:"):
        return db.session.get(Student, user_id.removeprefix("student:"))
    try:
        return db.session.get(User, int(user_id))
    except ValueError:
        return None
