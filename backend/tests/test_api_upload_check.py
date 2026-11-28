import base64
import os
import tempfile
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers import upload


PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class UploadCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_upload_dir = upload.UPLOAD_DIR
        upload.UPLOAD_DIR = self.tmp.name
        app = FastAPI()
        app.include_router(upload.router, prefix="/api/upload")
        self.client = TestClient(app)

    def tearDown(self):
        upload.UPLOAD_DIR = self.old_upload_dir
        self.tmp.cleanup()

    def test_blank_png_returns_no_person(self):
        response = self.client.post(
            "/api/upload/check",
            files={"file": ("photo.png", PNG_1X1, "image/png")},
            data={"view": "front"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["level"], "fail")
        self.assertEqual(body["primary_issue"], "no_person")
        self.assertTrue(body["url"].endswith(".png"))
        saved = [f for _, _, files in os.walk(self.tmp.name) for f in files]
        self.assertEqual(len(saved), 1)

    def test_rejects_unsupported_extension(self):
        response = self.client.post(
            "/api/upload/check",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
