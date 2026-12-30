"""Tests for gzip response compression and WebP image variant generation/serving."""
import gzip
import io
import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from PIL import Image
from werkzeug.datastructures import FileStorage

from test_base import EventHubTestCase
from extensions import db
from models import Event
from utils.cloudinary_upload import get_optimized_cloudinary_url
from utils.file_upload import save_file


class TestCompressionAndWebP(EventHubTestCase):
    def test_gzip_compresses_large_json_when_accepted(self):
        for i in range(10):
            db.session.add(Event(
                title=f"Long Descriptive Event Title Number {i} for Compression Check",
                description="Lorem ipsum dolor sit amet, consectetur adipiscing elit." * 5,
                category="Technical", venue="Main Auditorium",
                event_date=date.today() + timedelta(days=5), status="UPCOMING",
                event_scope="INTER", college_id=self.college_a.id, club_id=self.club_a1.id,
            ))
        db.session.commit()

        r = self.client.get("/api/public/events?per_page=50", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("Content-Encoding"), "gzip")
        self.assertIn("Accept-Encoding", r.headers.get("Vary", ""))
        raw = gzip.decompress(r.data)
        self.assertIn(b"Compression Check", raw)

        # Without Accept-Encoding: gzip, response stays uncompressed
        r_plain = self.client.get("/api/public/events?per_page=50", headers={"Accept-Encoding": "identity"})
        self.assertIsNone(r_plain.headers.get("Content-Encoding"))

    def test_save_file_keeps_original_and_creates_resized_webp(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            buf = io.BytesIO()
            Image.new("RGB", (1600, 900), color=(99, 102, 241)).save(buf, format="PNG")
            buf.seek(0)
            fs = FileStorage(stream=buf, filename="banner.png", content_type="image/png")

            with patch.dict(os.environ, {"UPLOAD_FOLDER": tmpdir}):
                url = save_file(fs, "events")
            self.assertIsNotNone(url)
            rel = url.removeprefix("/uploads/")
            orig_path = os.path.join(tmpdir, rel)
            webp_path = orig_path.rsplit(".", 1)[0] + ".webp"
            self.assertTrue(os.path.isfile(orig_path), "Original PNG must be kept")
            self.assertTrue(os.path.isfile(webp_path), "WebP sibling should be generated")
            with Image.open(webp_path) as wimg:
                self.assertEqual(wimg.format, "WEBP")
                self.assertLessEqual(wimg.width, 1280)

    def test_cloudinary_optimized_url_helper(self):
        src = "https://res.cloudinary.com/demo/image/upload/v123/eventhub/a.jpg"
        opt = get_optimized_cloudinary_url(src, width=800)
        self.assertIn("/upload/f_auto,q_auto,w_800,c_limit/", opt)
        # Non-Cloudinary URL untouched
        self.assertEqual(get_optimized_cloudinary_url("/uploads/a.jpg", 800), "/uploads/a.jpg")


if __name__ == "__main__":
    unittest.main()
