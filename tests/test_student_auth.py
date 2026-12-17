from io import BytesIO
import os
import tempfile
import unittest
from urllib.parse import quote
from unittest.mock import patch

from app import (
    create_app,
    initialize_admin_account,
    migrate_public_post_documents,
    migrate_student_phone_auth,
)
from app.extensions import db
from app.models import Ebook, Lecture, Material, Notice, PublicPost, Student
from sqlalchemy import inspect, text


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

    def test_phone_verified_student_can_sign_in_without_an_email(self):
        claims = {
            "uid": "firebase-phone-student",
            "phone_number": "+919876543210",
            "firebase": {"sign_in_provider": "phone"},
            "name": "Phone Student",
        }
        with patch("app.auth.verify_firebase_id_token", return_value=claims):
            response = self.client.post(
                "/account/student-session",
                json={"id_token": "phone-verified-token"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/account/student").status_code, 200)
        self.assertIn(
            "+919876543210",
            self.client.get("/account/student").get_data(as_text=True),
        )
        with self.app.app_context():
            student = db.session.get(Student, "firebase-phone-student")
            self.assertIsNone(student.email)
            self.assertEqual(student.phone_number, "+919876543210")

    def test_phone_sign_in_requires_a_valid_verified_number(self):
        claims = {
            "uid": "invalid-phone-student",
            "phone_number": "not-a-phone-number",
            "firebase": {"sign_in_provider": "phone"},
        }
        with patch("app.auth.verify_firebase_id_token", return_value=claims):
            response = self.client.post(
                "/account/student-session",
                json={"id_token": "phone-token"},
            )

        self.assertEqual(response.status_code, 401)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Student, "invalid-phone-student"))

    def test_existing_student_table_migrates_to_optional_email_and_phone(self):
        with self.app.app_context():
            db.session.execute(text("DROP TABLE student"))
            db.session.execute(
                text(
                    "CREATE TABLE student ("
                    "uid VARCHAR(128) NOT NULL PRIMARY KEY, "
                    "email VARCHAR(254) NOT NULL UNIQUE, "
                    "display_name VARCHAR(160) NOT NULL, "
                    "created_at DATETIME, "
                    "last_login_at DATETIME)"
                )
            )
            db.session.execute(
                text(
                    "INSERT INTO student "
                    "(uid, email, display_name) "
                    "VALUES ('legacy-student', 'legacy@example.com', 'Legacy Student')"
                )
            )
            db.session.commit()

            migrate_student_phone_auth()

            legacy_student = db.session.get(Student, "legacy-student")
            self.assertEqual(legacy_student.email, "legacy@example.com")
            phone_student = Student(
                uid="new-phone-student",
                email=None,
                phone_number="+919876543210",
            )
            db.session.add(phone_student)
            db.session.commit()
            self.assertEqual(phone_student.phone_number, "+919876543210")

    def test_missing_firebase_service_account_returns_setup_error(self):
        self.app.config["FIREBASE_SERVICE_ACCOUNT_JSON"] = ""

        response = self.client.post(
            "/account/student-session",
            json={"id_token": "token"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("not configured", response.json["error"].lower())

    def test_student_login_page_offers_phone_password_without_firebase(self):
        response = self.client.get("/account/student-login")

        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        self.assertIn('action="/account/student-phone-password"', page)
        self.assertIn('value="login"', page)
        self.assertIn('value="register"', page)
        self.assertIn("मोबाईल नंबरची मालकी पडताळली जात नाही", page)

    def test_phone_password_registration_and_login(self):
        registration = self.client.post(
            "/account/student-phone-password",
            data={
                "phone_number": "+919876543210",
                "password": "student-password",
                "operation": "register",
            },
        )

        self.assertEqual(registration.status_code, 302)
        self.assertEqual(registration.headers["Location"], "/account/student")
        with self.app.app_context():
            student = Student.query.filter_by(phone_number="+919876543210").one()
            self.assertNotEqual(student.password_hash, "student-password")
            self.assertTrue(student.check_password("student-password"))

        self.client.post("/account/student-logout")
        login = self.client.post(
            "/account/student-phone-password",
            data={
                "phone_number": "+919876543210",
                "password": "student-password",
                "operation": "login",
            },
        )
        self.assertEqual(login.status_code, 302)
        self.assertEqual(login.headers["Location"], "/account/student")
        self.assertEqual(self.client.get("/account/student").status_code, 200)

    def test_phone_password_login_rejects_wrong_password(self):
        with self.app.app_context():
            student = Student(uid="phone-password-student", phone_number="+919876543210")
            student.set_password("correct-password")
            db.session.add(student)
            db.session.commit()

        response = self.client.post(
            "/account/student-phone-password",
            data={
                "phone_number": "+919876543210",
                "password": "wrong-password",
                "operation": "login",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/account/student").status_code, 302)

    def test_phone_password_registration_requires_valid_phone_and_strong_password(self):
        response = self.client.post(
            "/account/student-phone-password",
            data={
                "phone_number": "9876543210",
                "password": "short",
                "operation": "register",
            },
        )

        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(Student.query.count(), 0)

    def test_anonymous_visitors_do_not_see_student_login_entry_points(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        self.assertIn("RAJLAXMI CAREER ACADEMY", page)
        self.assertNotIn("सरळसेवा भरती / Saral Seva", response.get_data(as_text=True))
        self.assertNotIn("पोलीस भरती / Police Bharti", response.get_data(as_text=True))
        self.assertNotIn("Student Login", page)
        self.assertNotIn('href="/account/student-login"', page)
        self.assertNotIn("विद्यार्थी म्हणून पुढे जा", page)
        self.assertIn("Admin Login", page)

    def test_general_information_pages_are_public(self):
        for path in ("/exams", "/study-material", "/lectures", "/notices", "/current-affairs", "/advertisements", "/ebooks", "/contact"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
        exams = self.client.get("/exams").get_data(as_text=True)
        self.assertIn("सरळसेवा / Saral Seva", exams)
        self.assertIn("पोलीस भरती / Police Bharti", exams)

    def test_contact_tab_displays_clickable_academy_contact_details(self):
        response = self.client.get("/contact")
        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        self.assertIn("RAJLAXMI CAREER ACADEMY", page)
        self.assertIn('href="tel:+919156409868"', page)
        self.assertIn("9156409868", page)
        self.assertIn('href="https://wa.me/919657341071"', page)
        self.assertIn("9657341071", page)
        self.assertIn('href="mailto:sanapsir2412@gmail.com"', page)
        self.assertIn("sanapsir2412@gmail.com", page)
        self.assertIn("संपर्क / Contact", page)

    def test_study_material_upload_and_exam_pages_are_exam_specific(self):
        self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )
        admin_page = self.client.get("/admin/").get_data(as_text=True)
        self.assertIn('name="exam" required', admin_page)
        self.assertIn("विशिष्ट परीक्षा निवडा / Select an exam", admin_page)

        for title, exam in (
            ("Fourth scholarship practice", "इयत्ता ४ थी शिष्यवृत्ती"),
            ("NMMS practice", "NMMS"),
        ):
            response = self.client.post(
                "/admin/material",
                data={
                    "title": title,
                    "exam": exam,
                    "description": "Exam-specific notes",
                    "file": (BytesIO(b"study notes"), f"{title}.txt", "text/plain"),
                },
                content_type="multipart/form-data",
            )
            self.assertEqual(response.status_code, 302)

        fourth_exam = quote("इयत्ता ४ थी शिष्यवृत्ती")
        fourth_page = self.client.get(f"/study-material?exam={fourth_exam}").get_data(as_text=True)
        nmms_page = self.client.get("/study-material?exam=NMMS").get_data(as_text=True)
        self.assertIn("Fourth scholarship practice", fourth_page)
        self.assertNotIn("NMMS practice", fourth_page)
        self.assertIn("NMMS practice", nmms_page)
        self.assertNotIn("Fourth scholarship practice", nmms_page)
        self.assertIn("exam=NMMS", self.client.get("/exams").get_data(as_text=True))

        with self.app.app_context():
            materials = Material.query.order_by(Material.id).all()
            self.assertEqual(
                [material.exam for material in materials],
                ["इयत्ता ४ थी शिष्यवृत्ती", "NMMS"],
            )

    def test_study_material_upload_rejects_missing_or_unknown_exam(self):
        self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )
        for exam in ("", "Not a listed exam"):
            with self.subTest(exam=exam):
                response = self.client.post(
                    "/admin/material",
                    data={
                        "title": "Uncategorized material",
                        "exam": exam,
                        "file": (BytesIO(b"study notes"), "notes.txt", "text/plain"),
                    },
                    content_type="multipart/form-data",
                    follow_redirects=True,
                )
                self.assertIn("विशिष्ट परीक्षा", response.get_data(as_text=True))
        with self.app.app_context():
            self.assertEqual(Material.query.count(), 0)

    def test_admin_can_delete_uploaded_material_lecture_and_notice(self):
        self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )
        self.client.post(
            "/admin/material",
            data={
                "title": "Removable study notes",
                "exam": "इयत्ता ४ थी शिष्यवृत्ती",
                "file": (BytesIO(b"study notes"), "notes.txt", "text/plain"),
            },
            content_type="multipart/form-data",
        )
        self.client.post(
            "/admin/lecture",
            data={
                "title": "Removable lecture",
                "video_url": "https://example.com/lecture",
            },
        )
        self.client.post(
            "/admin/notice",
            data={"title": "Removable notice"},
        )

        with self.app.app_context():
            material = Material.query.filter_by(title="Removable study notes").one()
            material_id = material.id
            material_path = os.path.join(
                self.app.config["UPLOAD_FOLDER"], "materials", material.filename
            )
            lecture_id = Lecture.query.filter_by(title="Removable lecture").one().id
            notice_id = Notice.query.filter_by(title="Removable notice").one().id
            self.assertTrue(os.path.isfile(material_path))

        dashboard = self.client.get("/admin/").get_data(as_text=True)
        self.assertIn(f"/admin/delete/material/{material_id}", dashboard)
        self.assertIn(f"/admin/delete/lecture/{lecture_id}", dashboard)
        self.assertIn(f"/admin/delete/notice/{notice_id}", dashboard)

        for kind, item_id in (
            ("material", material_id),
            ("lecture", lecture_id),
            ("notice", notice_id),
        ):
            response = self.client.post(f"/admin/delete/{kind}/{item_id}")
            self.assertEqual(response.status_code, 302)

        self.assertFalse(os.path.exists(material_path))
        with self.app.app_context():
            self.assertIsNone(db.session.get(Material, material_id))
            self.assertIsNone(db.session.get(Lecture, lecture_id))
            self.assertIsNone(db.session.get(Notice, notice_id))

    def test_admin_can_upload_ebook_and_public_can_read_it_from_ebook_tab(self):
        self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )
        response = self.client.post(
            "/admin/ebook",
            data={
                "title": "MPSC Preparation Guide",
                "description": "A public preparation guide.",
                "file": (BytesIO(b"%PDF-1.4 ebook content"), "mpsc-guide.pdf", "application/pdf"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            ebook = Ebook.query.filter_by(title="MPSC Preparation Guide").one()
            ebook_id = ebook.id

        homepage_html = self.client.get("/").get_data(as_text=True)
        self.assertIn("ई-बुक / eBooks", homepage_html)
        self.assertNotIn("MPSC Preparation Guide", homepage_html)

        library = self.client.get("/ebooks")
        self.assertEqual(library.status_code, 200)
        library_html = library.get_data(as_text=True)
        self.assertIn("MPSC Preparation Guide", library_html)
        self.assertIn("A public preparation guide.", library_html)
        self.assertIn(f'href="/ebooks/{ebook_id}"', library_html)

        ebook_response = self.client.get(f"/ebooks/{ebook_id}")
        self.assertEqual(ebook_response.status_code, 200)
        self.assertEqual(ebook_response.mimetype, "application/pdf")
        self.assertIn("inline", ebook_response.headers["Content-Disposition"])
        self.assertIn(b"%PDF-1.4 ebook content", ebook_response.data)

    def test_admin_rejects_non_pdf_ebooks(self):
        self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )
        response = self.client.post(
            "/admin/ebook",
            data={
                "title": "Invalid eBook",
                "description": "This is not a PDF.",
                "file": (BytesIO(b"plain text"), "notes.txt", "text/plain"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        self.assertIn("फक्त PDF फाईल", response.get_data(as_text=True))
        with self.app.app_context():
            self.assertIsNone(Ebook.query.filter_by(title="Invalid eBook").first())

    def test_public_post_supports_image_zoom_and_inline_pdf(self):
        self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )
        response = self.client.post(
            "/admin/public-post",
            data={
                "post_type": "advertisement",
                "title": "Admission notice",
                "body": "Details in the attached PDF.",
                "external_url": "https://example.gov.in/mpsc",
                "image": (BytesIO(b"image-bytes"), "notice.png", "image/png"),
                "document": (BytesIO(b"%PDF-1.4 test document"), "notice.pdf", "application/pdf"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            post = PublicPost.query.filter_by(title="Admission notice").one()
            image_filename = post.image_filename
            document_filename = post.document_filename

        homepage = self.client.get("/")
        homepage_html = homepage.get_data(as_text=True)
        self.assertIn("post-image-trigger", homepage_html)
        self.assertIn('class="post-resource-tabs"', homepage_html)
        self.assertIn('data-resource-tab="pdf"', homepage_html)
        self.assertIn('data-resource-tab="website"', homepage_html)
        self.assertIn(f"/public-document/{document_filename}", homepage_html)
        self.assertIn(f">{'Admission notice'}</a>", homepage_html)
        self.assertIn('href="https://example.gov.in/mpsc"', homepage_html)
        self.assertIn('rel="noopener noreferrer">अधिकृत वेबसाइट', homepage_html)
        pdf_preview = (
            f'<iframe class="public-post-pdf" '
            f'src="/public-document/{document_filename}"'
        )
        self.assertLess(homepage_html.index(pdf_preview), homepage_html.index(
            'href="https://example.gov.in/mpsc"'
        ))

        image_response = self.client.get(f"/public-image/{image_filename}")
        self.assertEqual(image_response.status_code, 200)
        self.assertEqual(image_response.mimetype, "image/png")
        self.assertIn(b"image-bytes", image_response.data)

        pdf_response = self.client.get(f"/public-document/{document_filename}")
        self.assertEqual(pdf_response.status_code, 200)
        self.assertEqual(pdf_response.mimetype, "application/pdf")
        self.assertIn("inline", pdf_response.headers["Content-Disposition"])
        self.assertIn(b"%PDF-1.4", pdf_response.data)

        public_ads_html = self.client.get("/advertisements").get_data(as_text=True)
        self.assertIn(f"/public-document/{document_filename}", public_ads_html)
        self.assertIn("image-zoom-dialog", public_ads_html)
        pdf_open_link = (
            f'<a class="post-open-link" href="/public-document/{document_filename}" '
            'target="_blank" rel="noopener">PDF उघडा / Open PDF ↗</a>'
        )
        self.assertLess(
            public_ads_html.index(pdf_open_link),
            public_ads_html.index(
                'class="post-open-link post-website-link" '
                'href="https://example.gov.in/mpsc"'
            ),
        )
        self.assertLess(public_ads_html.index(pdf_preview), public_ads_html.index(
            'href="https://example.gov.in/mpsc"'
        ))

        self.client.post(
            "/admin/public-post",
            data={
                "post_type": "affairs",
                "title": "Current affairs briefing",
                "external_url": "https://example.gov.in/current-affairs",
                "document": (
                    BytesIO(b"%PDF-1.4 current affairs"),
                    "current-affairs.pdf",
                    "application/pdf",
                ),
            },
            content_type="multipart/form-data",
        )
        current_affairs_html = self.client.get("/current-affairs").get_data(as_text=True)
        with self.app.app_context():
            affairs_post = PublicPost.query.filter_by(
                title="Current affairs briefing"
            ).one()
            affairs_preview = (
                f'<iframe class="public-post-pdf" '
                f'src="/public-document/{affairs_post.document_filename}"'
            )
        self.assertLess(
            current_affairs_html.index(affairs_preview),
            current_affairs_html.index('href="https://example.gov.in/current-affairs"'),
        )

    def test_public_post_rejects_non_pdf_documents(self):
        self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )
        response = self.client.post(
            "/admin/public-post",
            data={
                "post_type": "affairs",
                "title": "Invalid attachment",
                "document": (BytesIO(b"not a pdf"), "notes.txt", "text/plain"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        self.assertIn("फक्त PDF दस्तऐवज", response.get_data(as_text=True))
        with self.app.app_context():
            self.assertIsNone(PublicPost.query.filter_by(title="Invalid attachment").first())

    def test_public_post_rejects_non_http_official_urls(self):
        self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )
        response = self.client.post(
            "/admin/public-post",
            data={
                "post_type": "advertisement",
                "title": "Unsafe link",
                "external_url": "javascript:alert(1)",
            },
            follow_redirects=True,
        )

        self.assertIn("योग्य http किंवा https URL", response.get_data(as_text=True))
        with self.app.app_context():
            self.assertIsNone(PublicPost.query.filter_by(title="Unsafe link").first())

    def test_existing_public_post_table_gets_document_column(self):
        with self.app.app_context():
            db.drop_all()
            db.session.execute(
                text(
                    "CREATE TABLE public_post ("
                    "id INTEGER PRIMARY KEY, "
                    "post_type VARCHAR(30) NOT NULL, "
                    "title VARCHAR(180) NOT NULL, "
                    "body TEXT, "
                    "image_filename VARCHAR(255) NOT NULL DEFAULT '', "
                    "created_at DATETIME)"
                )
            )
            db.session.commit()
            db.create_all()
            migrate_public_post_documents()

            columns = {
                column["name"]
                for column in inspect(db.engine).get_columns("public_post")
            }
            self.assertIn("document_filename", columns)
            self.assertIn("external_url", columns)

    def test_admin_login_does_not_fall_through_to_student_access(self):
        response = self.client.post(
            "/account/login",
            data={"username": "wrong-admin", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("चुकीचा", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_valid_admin_login_opens_admin_dashboard(self):
        response = self.client.post(
            "/account/login",
            data={"username": "test-admin", "password": "test-admin-password"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/admin/"))
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get("/account/student").status_code, 403)

    def test_one_time_admin_credential_reset_uses_environment_once(self):
        with patch.dict(
            os.environ,
            {
                "ADMIN_USERNAME": "test-admin",
                "ADMIN_PASSWORD": "updated-admin-password",
                "RESET_ADMIN_CREDENTIALS_ONCE": "true",
            },
        ):
            with self.app.app_context():
                initialize_admin_account(self.app)

            response = self.client.post(
                "/account/login",
                data={"username": "test-admin", "password": "updated-admin-password"},
            )
            self.assertEqual(response.status_code, 302)

            with patch.dict(os.environ, {"ADMIN_PASSWORD": "later-password"}):
                with self.app.app_context():
                    initialize_admin_account(self.app)
                self.client.get("/account/logout")
                old_password_response = self.client.post(
                    "/account/login",
                    data={"username": "test-admin", "password": "later-password"},
                )
                self.assertEqual(old_password_response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
