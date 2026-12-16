import os
import tempfile
import unittest
from io import BytesIO
from unittest.mock import Mock, patch

from flask import Flask
from werkzeug.datastructures import FileStorage

from app.storage import delete_upload, save_upload, serve_upload


class SupabaseStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.app = Flask(__name__)
        self.app.config.update(
            STORAGE_BACKEND="supabase",
            UPLOAD_FOLDER=self.temp_dir.name,
            SUPABASE_URL="https://project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="server-secret",
            SUPABASE_STORAGE_BUCKET="admin-content",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    @patch("app.storage.requests.request")
    def test_upload_saves_file_to_supabase_storage(self, request):
        request.return_value = Mock(ok=True)
        upload = FileStorage(
            stream=BytesIO(b"study material"),
            filename="notes.txt",
            content_type="text/plain",
        )

        with self.app.app_context():
            save_upload(upload, "materials", "unique_notes.txt")

        request.assert_called_once()
        args, kwargs = request.call_args
        self.assertEqual(args[:2], (
            "POST",
            "https://project.supabase.co/storage/v1/object/admin-content/materials/unique_notes.txt",
        ))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer server-secret")
        self.assertEqual(kwargs["headers"]["Content-Length"], str(len(b"study material")))
        self.assertEqual(kwargs["data"].read(), b"study material")
        self.assertFalse(os.path.exists(
            os.path.join(self.temp_dir.name, "materials", "unique_notes.txt")
        ))

    @patch("app.storage.requests.request")
    def test_delete_removes_supabase_object(self, request):
        request.return_value = Mock(ok=True)

        with self.app.app_context():
            delete_upload("ebooks", "guide.pdf")

        args, kwargs = request.call_args
        self.assertEqual(args[:2], (
            "DELETE",
            "https://project.supabase.co/storage/v1/object/admin-content",
        ))
        self.assertEqual(kwargs["json"], {"prefixes": ["ebooks/guide.pdf"]})

    @patch("app.storage.requests.request")
    def test_serve_redirects_to_a_temporary_signed_url(self, request):
        response = Mock(ok=True)
        response.json.return_value = {
            "signedURL": "/object/sign/admin-content/ebooks/guide.pdf?token=signed"
        }
        request.return_value = response

        with self.app.test_request_context(), self.app.app_context():
            result = serve_upload("ebooks", "guide.pdf")

        self.assertEqual(
            result.location,
            "https://project.supabase.co/storage/v1/object/sign/"
            "admin-content/ebooks/guide.pdf?token=signed",
        )
        args, kwargs = request.call_args
        self.assertIn("/storage/v1/object/sign/", args[1])
        self.assertEqual(kwargs["json"], {"expiresIn": 3600})

    @patch("app.storage.requests.request")
    def test_material_download_uses_attachment_signed_url(self, request):
        response = Mock(ok=True)
        response.json.return_value = {
            "signedURL": "/object/sign/admin-content/materials/notes.pdf"
        }
        request.return_value = response

        with self.app.test_request_context(), self.app.app_context():
            serve_upload("materials", "notes.pdf", as_attachment=True)

        self.assertEqual(
            request.call_args.kwargs["json"],
            {"expiresIn": 3600, "download": True},
        )


if __name__ == "__main__":
    unittest.main()
