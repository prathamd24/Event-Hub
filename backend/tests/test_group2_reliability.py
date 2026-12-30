"""Tests for Group 2 reliability items: staging noindex, client error logging, feature flags."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from test_base import EventHubTestCase
from utils.feature_flags import is_enabled, get_public_flags


class TestGroup2Reliability(EventHubTestCase):
    def test_staging_sets_noindex_header_production_does_not(self):
        with patch.dict(os.environ, {"APP_ENV": "staging"}):
            r = self.client.get("/")
            self.assertEqual(r.headers.get("X-Robots-Tag"), "noindex, nofollow")
        with patch.dict(os.environ, {"APP_ENV": "production"}):
            r2 = self.client.get("/")
            self.assertIsNone(r2.headers.get("X-Robots-Tag"))

    def test_client_error_endpoint_logs_version_and_redacts_pii(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            r = self.client.post("/api/telemetry/client-error", json={
                "message": "Crash for alice@example.com with Bearer secretToken.123",
                "stack": "at Foo (app.js:10)",
                "source": "ErrorBoundary",
                "route": "/events",
                "version": "1.2.3",
            })
        self.assertEqual(r.status_code, 202)
        out = buf.getvalue()
        self.assertIn("client_crash_report", out)
        self.assertIn("1.2.3", out)
        self.assertNotIn("alice@example.com", out)
        self.assertNotIn("secretToken.123", out)

    def test_client_error_endpoint_is_rate_limited(self):
        for _ in range(20):
            r = self.client.post("/api/telemetry/client-error", json={"message": "boom"})
            self.assertEqual(r.status_code, 202)
        r_over = self.client.post("/api/telemetry/client-error", json={"message": "boom"})
        self.assertEqual(r_over.status_code, 429)
        self.assertIn("Retry-After", r_over.headers)

    def test_feature_flags_default_off_and_toggle_via_env(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FEATURE_NEW_SEARCH_UI", None)
            os.environ.pop("FEATURE_FLAGS", None)
            self.assertFalse(is_enabled("new_search_ui"))
            r = self.client.get("/api/public/flags")
            self.assertEqual(r.status_code, 200)
            self.assertFalse(r.get_json()["new_search_ui"])

        with patch.dict(os.environ, {"FEATURE_NEW_SEARCH_UI": "true"}):
            self.assertTrue(is_enabled("new_search_ui"))
            r = self.client.get("/api/public/flags")
            self.assertTrue(r.get_json()["new_search_ui"])
            # Private/unknown flags are never exposed
            self.assertNotIn("internal_secret_flag", get_public_flags())


if __name__ == "__main__":
    unittest.main()

