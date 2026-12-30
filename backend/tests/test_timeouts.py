"""Timeout configuration verification tests."""
import importlib
import os
import unittest
from unittest.mock import patch


class TestTimeoutsConfig(unittest.TestCase):
    def test_postgres_engine_options_set_connect_and_statement_timeout(self):
        import config
        for raw_url in (
            "postgresql://u:p@localhost:5432/testdb",
            "postgres://u:p@localhost:5432/testdb",
        ):
            with patch.dict(os.environ, {
                "DATABASE_URL": raw_url,
                "JWT_SECRET_KEY": "test-secret",
                "FLASK_ENV": "testing",
            }):
                reloaded = importlib.reload(config)
                self.assertTrue(
                    reloaded.Config.SQLALCHEMY_DATABASE_URI.startswith("postgresql+psycopg2://"),
                    f"Expected psycopg2 driver for {raw_url}",
                )
                opts = reloaded.Config.SQLALCHEMY_ENGINE_OPTIONS
                self.assertTrue(opts.get("pool_pre_ping"))
                self.assertEqual(opts["connect_args"]["connect_timeout"], 10)
                self.assertIn("statement_timeout=10000", opts["connect_args"]["options"])

        # Neon pooled host: must set endpoint=<id> (without -pooler) and omit startup statement_timeout
        with patch.dict(os.environ, {
            "DATABASE_URL": "postgresql://u:p@ep-sample-1234-pooler.us-east-1.aws.neon.tech/neondb?sslmode=require",
            "JWT_SECRET_KEY": "test-secret",
            "FLASK_ENV": "testing",
        }):
            reloaded = importlib.reload(config)
            opts = reloaded.Config.SQLALCHEMY_ENGINE_OPTIONS
            self.assertEqual(opts["connect_args"]["connect_timeout"], 10)
            self.assertEqual(opts["connect_args"]["options"], "endpoint=ep-sample-1234")

        # Neon direct host: sets both endpoint=<id> and statement_timeout
        with patch.dict(os.environ, {
            "DATABASE_URL": "postgresql://u:p@ep-sample-1234.us-east-1.aws.neon.tech/neondb?sslmode=require",
            "JWT_SECRET_KEY": "test-secret",
            "FLASK_ENV": "testing",
        }):
            reloaded = importlib.reload(config)
            opts = reloaded.Config.SQLALCHEMY_ENGINE_OPTIONS
            self.assertEqual(opts["connect_args"]["options"], "endpoint=ep-sample-1234 -c statement_timeout=10000")

        # Restore SQLite test env cleanly
        with patch.dict(os.environ, {
            "DATABASE_URL": "sqlite:///:memory:",
            "JWT_SECRET_KEY": "test-only-secret-key-not-for-production",
            "FLASK_ENV": "testing",
        }):
            importlib.reload(config)

    def test_smtp_uses_timeout(self):
        path = os.path.join(os.path.dirname(__file__), "..", "routes", "otp.py")
        src = open(path, encoding="utf-8").read()
        self.assertIn("timeout=10", src)

    def test_gemini_uses_timeout(self):
        path = os.path.join(os.path.dirname(__file__), "..", "routes", "telemetry.py")
        src = open(path, encoding="utf-8").read()
        self.assertIn('"timeout": 15', src)

    def test_cloudinary_uses_timeout(self):
        path = os.path.join(os.path.dirname(__file__), "..", "utils", "cloudinary_upload.py")
        src = open(path, encoding="utf-8").read()
        self.assertIn("timeout=15", src)


if __name__ == "__main__":
    unittest.main()

