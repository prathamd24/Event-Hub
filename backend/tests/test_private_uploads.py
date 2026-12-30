"""Tests for persistent upload routing and private payment screenshot access control."""
import os
import tempfile
import unittest
from unittest.mock import patch

from test_base import EventHubTestCase
from extensions import db
from models import EventRegistration
from utils.cloudinary_upload import smart_upload


class TestPrivateUploads(EventHubTestCase):
    def test_public_uploads_route_blocks_payment_screenshots(self):
        for path in (
            "/uploads/payment_screenshots/abc.png",
            "/uploads/payments/xyz.jpg",
        ):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 403, f"Public path {path} must be refused")

    def test_private_payment_proof_requires_auth_and_ownership(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = os.path.join(tmpdir, "payment_screenshots")
            os.makedirs(folder, exist_ok=True)
            fpath = os.path.join(folder, "receipt1.png")
            with open(fpath, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\nfake")

            self.reg_a.payment_screenshot_url = "/api/files/payment-proof/payment_screenshots/receipt1.png"
            db.session.commit()

            orig_root = self.app.root_path
            self.app.root_path = tmpdir
            self.app.config["UPLOAD_FOLDER"] = "."
            try:
                # Anonymous refused
                r = self.client.get(f"/api/files/payment-proof/registration/{self.reg_a.id}")
                self.assertEqual(r.status_code, 401)
                # Outsider student refused
                r = self.client.get(
                    f"/api/files/payment-proof/registration/{self.reg_a.id}",
                    headers=self.auth_header(self.student_b),
                )
                self.assertEqual(r.status_code, 403)
                # Other college admin refused
                r = self.client.get(
                    f"/api/files/payment-proof/registration/{self.reg_a.id}",
                    headers=self.auth_header(self.admin_b),
                )
                self.assertEqual(r.status_code, 403)
                # Owning student ALLOWED with private no-store header
                r = self.client.get(
                    f"/api/files/payment-proof/registration/{self.reg_a.id}",
                    headers=self.auth_header(self.student_a),
                )
                self.assertEqual(r.status_code, 200)
                self.assertIn("private", r.headers.get("Cache-Control", ""))
                # Owning club coordinator ALLOWED
                r = self.client.get(
                    f"/api/files/payment-proof/registration/{self.reg_a.id}",
                    headers=self.auth_header(self.coord_a1),
                )
                self.assertEqual(r.status_code, 200)
                # Direct filename route also blocks outsider
                r = self.client.get(
                    "/api/files/payment-proof/payment_screenshots/receipt1.png",
                    headers=self.auth_header(self.student_b),
                )
                self.assertEqual(r.status_code, 403)
            finally:
                self.app.root_path = orig_root
                self.app.config["UPLOAD_FOLDER"] = "uploads"

    def test_private_cloudinary_ref_redirects_to_signed_url_for_owner_only(self):
        self.reg_a.payment_screenshot_url = "private:eventhub/payments/abc123"
        db.session.commit()

        # Outsider blocked before signing
        r = self.client.get(
            f"/api/files/payment-proof/registration/{self.reg_a.id}",
            headers=self.auth_header(self.student_b),
        )
        self.assertEqual(r.status_code, 403)

        # Owner gets signed redirect
        with patch("utils.cloudinary_upload.get_signed_private_url", return_value="https://res.cloudinary.com/demo/signed"):
            r = self.client.get(
                f"/api/files/payment-proof/registration/{self.reg_a.id}",
                headers=self.auth_header(self.student_a),
            )
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["Location"], "https://res.cloudinary.com/demo/signed")

    def test_smart_upload_uses_cloudinary_when_configured(self):
        with patch("utils.cloudinary_upload.use_cloudinary", return_value=True):
            with patch("utils.cloudinary_upload.upload_to_cloudinary", return_value="private:eventhub/payments/p1") as mock_up:
                ref = smart_upload(object(), "payment_screenshots", is_private=True)
        self.assertEqual(ref, "private:eventhub/payments/p1")
        mock_up.assert_called_once()

    def test_smart_upload_local_fallback_never_returns_public_uploads_for_private(self):
        with patch("utils.cloudinary_upload.use_cloudinary", return_value=False):
            with patch("utils.file_upload.save_file", return_value="/uploads/payment_screenshots/abc.png"):
                ref = smart_upload(object(), "payment_screenshots", is_private=True)
        self.assertEqual(ref, "/api/files/payment-proof/payment_screenshots/abc.png")


if __name__ == "__main__":
    unittest.main()
