"""Tests ensuring authenticated/private API routes send Cache-Control: private, no-store."""
import unittest
from test_base import EventHubTestCase


class TestCacheHeaders(EventHubTestCase):
    def test_private_api_routes_disable_shared_caching(self):
        r1 = self.client.get("/api/auth/me", headers=self.auth_header(self.student_a))
        self.assertEqual(r1.status_code, 200)
        self.assertIn("private", r1.headers.get("Cache-Control", ""))
        self.assertIn("no-store", r1.headers.get("Cache-Control", ""))

        r2 = self.client.get("/api/notifications", headers=self.auth_header(self.student_a))
        self.assertEqual(r2.status_code, 200)
        self.assertIn("no-store", r2.headers.get("Cache-Control", ""))

        r3 = self.client.get("/api/public/flags")
        self.assertEqual(r3.status_code, 200)
        self.assertNotIn("private", r3.headers.get("Cache-Control", ""))


if __name__ == "__main__":
    unittest.main()

