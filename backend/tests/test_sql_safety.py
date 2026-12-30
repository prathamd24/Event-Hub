"""SQL injection hardening tests for /api/telemetry/ask."""
import os
import sys
import types
import unittest
from unittest.mock import patch, MagicMock

from test_base import EventHubTestCase
from routes.telemetry import validate_readonly_select


class TestTelemetrySQLSafety(EventHubTestCase):
    def test_validator_blocks_dangerous_queries(self):
        bad_queries = [
            "DROP TABLE events",
            "DELETE FROM events WHERE 1=1",
            "SELECT * FROM events; DROP TABLE events",
            "SELECT * FROM events -- comment",
            "SELECT /* bypass */ * FROM events",
            "SELECT * FROM users",
            "SELECT email, password_hash FROM users",
            "SELECT * FROM otps",
            "SELECT * FROM events UNION SELECT name, email FROM users",
            "WITH x AS (DELETE FROM events RETURNING *) SELECT * FROM x",
            "SELECT pg_sleep(10) FROM events",
            "SELECT * FROM information_schema.tables",
            "SELECT * FROM events WHERE 1=1 INTO outfile",
        ]
        for q in bad_queries:
            ok, _, reason = validate_readonly_select(q)
            self.assertFalse(ok, f"Should have blocked: {q} (got ok=True)")
            self.assertTrue(reason)

    def test_validator_allows_safe_select_and_caps_rows(self):
        ok, safe_sql, _ = validate_readonly_select("SELECT title, status FROM events;")
        self.assertTrue(ok)
        self.assertIn("LIMIT 100", safe_sql)

    def test_ask_rejects_non_admin(self):
        r = self.client.post("/api/telemetry/ask", json={"question": "count events"})
        self.assertEqual(r.status_code, 401)
        r = self.client.post(
            "/api/telemetry/ask",
            json={"question": "count events"},
            headers=self.auth_header(self.admin_a),
        )
        self.assertEqual(r.status_code, 403)

    def _run_ask_with_fake_sql(self, fake_sql):
        fake_genai = types.ModuleType("google.generativeai")
        fake_genai.configure = lambda **kwargs: None
        mock_model = MagicMock()
        mock_model.generate_content.return_value = MagicMock(text=fake_sql)
        fake_genai.GenerativeModel = lambda **kwargs: mock_model

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key-for-test"}):
            with patch.dict(sys.modules, {"google.generativeai": fake_genai}):
                return self.client.post(
                    "/api/telemetry/ask",
                    json={"question": "test"},
                    headers=self.auth_header(self.admin_platform),
                )

    def test_ask_blocks_malicious_ai_output(self):
        r = self._run_ask_with_fake_sql("SELECT email, password_hash FROM users")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Blocked unsafe query", r.get_json()["error"])

    def test_ask_executes_safe_ai_query(self):
        r = self._run_ask_with_fake_sql("SELECT title, status FROM events")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertEqual(data["rowCount"], 3)
        self.assertIn("title", data["columns"])


if __name__ == "__main__":
    unittest.main()
