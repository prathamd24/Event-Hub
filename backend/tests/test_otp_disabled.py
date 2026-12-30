"""Confirms /api/otp endpoints are disabled (returns 404) while code remains."""
from test_base import EventHubTestCase


class TestOtpDisabled(EventHubTestCase):
    def test_otp_send_email_is_disabled(self):
        res = self.client.post("/api/otp/send-email", json={"email": "student@alpha.edu"})
        self.assertEqual(res.status_code, 404)

    def test_otp_verify_is_disabled(self):
        res = self.client.post("/api/otp/verify", json={"identifier": "student@alpha.edu", "code": "123456"})
        self.assertEqual(res.status_code, 404)
