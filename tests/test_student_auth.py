import os
import tempfile
import unittest
from unittest.mock import patch

from app import create_app
from app.extensions import db
from app.models import Student


class StudentAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.environment = patch.dict(
            os.environ,
            {
                "DATABASE_URL": "sqlite://",
                "UPLOAD_FOLDER": self.temp_dir.name,
                "SECRET_KEY": "test-secret",
                "ADMIN_USERNAME": "test-admin",
                "ADMIN_PASSWORD": "test-admin-password",
            },
        )
        self.environment.start()
        self.app = create_app()
        self.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
        self.environment.stop()
        self.temp_dir.cleanup()

    def test_verified_student_can_sign_in_but_cannot_access_admin(self):
        claims = {
            "uid": "firebase-student-uid",
            "email": "student@example.com",
            "email_verified": True,
            "firebase": {"sign_in_provider": "password"},
            "name": "Student",
        }
        with patch("app.auth.verify_firebase_id_token", return_value=claims):
            response = self.client.post(
                "/account/student-session",
                json={"id_token": "verified-token"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["redirect_url"], "/account/student")
        self.assertEqual(self.client.get("/account/student").status_code, 200)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/admin/").status_code, 403)

        with self.app.app_context():
            student = db.session.get(Student, "firebase-student-uid")
            self.assertEqual(student.email, "student@example.com")

    def test_unverified_firebase_email_is_rejected(self):
        claims = {
            "uid": "unverified-student",
            "email": "unverified@example.com",
            "email_verified": False,
            "firebase": {"sign_in_provider": "password"},
        }
        with patch("app.auth.verify_firebase_id_token", return_value=claims):
            response = self.client.post(
                "/account/student-session",
                json={"id_token": "unverified-token"},
            )

        self.assertEqual(response.status_code, 403)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Student, "unverified-student"))

    def test_missing_firebase_service_account_returns_setup_error(self):
        self.app.config["FIREBASE_SERVICE_ACCOUNT_JSON"] = ""

        response = self.client.post(
            "/account/student-session",
            json={"id_token": "token"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("not configured", response.json["error"].lower())

    def test_student_login_page_explains_missing_firebase_configuration(self):
        response = self.client.get("/account/student-login")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Firebase Web App config", response.get_data(as_text=True))

    def test_anonymous_visitors_start_at_the_role_selection_portal(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/account/portal", response.headers["Location"])
        portal = self.client.get("/account/portal")
        self.assertEqual(portal.status_code, 200)
        self.assertIn("विद्यार्थी पोर्टल", portal.get_data(as_text=True))
        self.assertIn("प्रशासक प्रवेश", portal.get_data(as_text=True))

    def test_learning_pages_require_authentication(self):
        for path in ("/exams", "/study-material", "/lectures", "/notices"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/account/portal", response.headers["Location"])

    def test_admin_login_does_not_fall_through_to_student_access(self):
        response = self.client.post(
            "/account/login",
            data={"username": "wrong-admin", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("चुकीचा", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.assertIn("/account/portal", self.client.get("/").headers["Location"])

    def test_valid_admin_login_opens_admin_dashboard(self):
        response = self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/admin/"))
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get("/account/student").status_code, 403)


if __name__ == "__main__":
    unittest.main()
