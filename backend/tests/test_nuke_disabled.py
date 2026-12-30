"""Tests ensuring /api/platform-admin/nuke-test-data is disabled in production."""
import os
import unittest
from unittest.mock import patch

from test_base import EventHubTestCase
from models import College, User


class TestNukeDisabled(EventHubTestCase):
    def test_nuke_refused_in_production_even_for_platform_admin(self):
        with patch.dict(os.environ, {"FLASK_ENV": "production", "ALLOW_NUKE_TEST_DATA": "true"}):
            r = self.client.post(
                "/api/platform-admin/nuke-test-data",
                json={"confirm": "NUKE_ALL_DATA"},
                headers=self.auth_header(self.admin_platform),
            )
        self.assertEqual(r.status_code, 403)
        # Data must remain intact
        self.assertEqual(College.query.count(), 2)
        self.assertGreater(User.query.count(), 1)

    def test_nuke_refused_when_env_flag_missing(self):
        with patch.dict(os.environ, {"FLASK_ENV": "testing", "ALLOW_NUKE_TEST_DATA": "false"}):
            r = self.client.post(
                "/api/platform-admin/nuke-test-data",
                json={"confirm": "NUKE_ALL_DATA"},
                headers=self.auth_header(self.admin_platform),
            )
        self.assertEqual(r.status_code, 403)
        self.assertEqual(College.query.count(), 2)

    def test_nuke_refused_for_non_admin(self):
        with patch.dict(os.environ, {"FLASK_ENV": "testing", "ALLOW_NUKE_TEST_DATA": "true"}):
            r = self.client.post(
                "/api/platform-admin/nuke-test-data",
                json={"confirm": "NUKE_ALL_DATA"},
                headers=self.auth_header(self.admin_a),
            )
        self.assertEqual(r.status_code, 403)
        self.assertEqual(College.query.count(), 2)


if __name__ == "__main__":
    unittest.main()
