"""Rate-limit enforcement tests (429 + Retry-After header)."""
import unittest
from test_base import EventHubTestCase
from utils.rate_limit import reset_rate_limits


class TestRateLimits(EventHubTestCase):
    def setUp(self):
        super().setUp()
        reset_rate_limits()

    def test_otp_send_rate_limited_with_retry_after(self):
        # Limit is 3/minute on /api/otp/send-email
        for i in range(3):
            r = self.client.post("/api/otp/send-email", json={"email": f"u{i}@test.edu"})
            self.assertEqual(r.status_code, 200, f"Request {i+1} should succeed")
        r = self.client.post("/api/otp/send-email", json={"email": "u4@test.edu"})
        self.assertEqual(r.status_code, 429)
        self.assertIn("Retry-After", r.headers)
        self.assertGreaterEqual(int(r.headers["Retry-After"]), 1)

    def test_otp_verify_rate_limited(self):
        for _ in range(10):
            r = self.client.post("/api/otp/verify", json={"identifier": "x@test.edu", "code": "000000"})
            self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/otp/verify", json={"identifier": "x@test.edu", "code": "000000"})
        self.assertEqual(r.status_code, 429)
        self.assertIn("Retry-After", r.headers)

    def test_telemetry_ask_rate_limited(self):
        # Even without GEMINI_API_KEY (503), rate limiter runs first and blocks at 11th call
        for _ in range(10):
            r = self.client.post(
                "/api/telemetry/ask",
                json={"question": "test"},
                headers=self.auth_header(self.admin_platform),
            )
            self.assertNotEqual(r.status_code, 429)
        r = self.client.post(
            "/api/telemetry/ask",
            json={"question": "test"},
            headers=self.auth_header(self.admin_platform),
        )
        self.assertEqual(r.status_code, 429)
        self.assertIn("Retry-After", r.headers)

    def test_auth_login_rate_limited(self):
        for _ in range(20):
            r = self.client.post("/api/auth/login", headers=self.auth_header(self.student_a))
            self.assertEqual(r.status_code, 200)
        r = self.client.post("/api/auth/login", headers=self.auth_header(self.student_a))
        self.assertEqual(r.status_code, 429)
        self.assertIn("Retry-After", r.headers)


if __name__ == "__main__":
    unittest.main()
