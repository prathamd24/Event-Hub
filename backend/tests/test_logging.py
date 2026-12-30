"""Structured logging tests: request ID propagation and secret/PII redaction."""
import io
import json
import unittest
from contextlib import redirect_stdout

from test_base import EventHubTestCase
from utils.logging_utils import logger


class TestStructuredLogging(EventHubTestCase):
    def test_response_includes_generated_request_id(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        req_id = r.headers.get("X-Request-ID")
        self.assertTrue(req_id and len(req_id) >= 16)

    def test_response_echoes_valid_incoming_request_id(self):
        r = self.client.get("/", headers={"X-Request-ID": "trace-abc-123"})
        self.assertEqual(r.headers.get("X-Request-ID"), "trace-abc-123")

    def test_invalid_incoming_request_id_is_replaced(self):
        r = self.client.get("/", headers={"X-Request-ID": "bad id with spaces; DROP"})
        self.assertNotEqual(r.headers.get("X-Request-ID"), "bad id with spaces; DROP")

    def test_logger_redacts_secrets_and_personal_data(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            logger.info(
                "user_event Bearer superSecretJwt.abc.xyz for alice@example.com",
                password="my-password",
                email="alice@example.com",
                otp="123456",
                authorization="Bearer abc.def.ghi",
                safe_field="ok",
            )
        line = buf.getvalue().strip()
        record = json.loads(line)
        self.assertEqual(record["password"], "[REDACTED]")
        self.assertEqual(record["email"], "[REDACTED]")
        self.assertEqual(record["otp"], "[REDACTED]")
        self.assertEqual(record["authorization"], "[REDACTED]")
        self.assertEqual(record["safe_field"], "ok")
        self.assertNotIn("superSecretJwt", record["msg"])
        self.assertNotIn("alice@example.com", record["msg"])

    def test_otp_endpoint_never_logs_code_or_email(self):
        # /api/otp is disabled in production; mount otp_bp only on this isolated test client
        # so we still verify redaction while the blueprint code remains in the repo.
        from app import create_app
        from routes.otp import otp_bp
        otp_app = create_app()
        otp_app.config["TESTING"] = True
        otp_app.register_blueprint(otp_bp, url_prefix="/api/otp")
        buf = io.StringIO()
        with otp_app.app_context():
            with redirect_stdout(buf):
                r = otp_app.test_client().post("/api/otp/send-email", json={"email": "secretuser@college.edu"})
        self.assertEqual(r.status_code, 200)
        out = buf.getvalue()
        self.assertNotIn("secretuser@college.edu", out)
        self.assertNotIn("DEBUG: OTP", out)


if __name__ == "__main__":
    unittest.main()

