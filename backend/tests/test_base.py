"""
Shared test base ensuring tests ALWAYS run against an isolated in-memory
SQLite database and NEVER touch the live database or real Firebase credentials.
"""
import os
import sys
import unittest
from datetime import date, timedelta
from unittest.mock import patch

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# MUST be set BEFORE importing app/config/extensions so .env cannot override them.
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-not-for-production"
os.environ["FLASK_ENV"] = "testing"
os.environ["RUN_MIGRATIONS"] = "false"
os.environ["DISABLE_FIREBASE_INIT"] = "true"

from app import create_app  # noqa: E402
from extensions import db  # noqa: E402
from models import College, Club, Event, EventRegistration, TeamRegistration, TeamMember, User, ClubCoordinator  # noqa: E402
from utils.cache import response_cache  # noqa: E402
from utils.rate_limit import reset_rate_limits  # noqa: E402


class EventHubTestCase(unittest.TestCase):
    def setUp(self):
        # Safety gate: refuse to run against anything other than SQLite memory DB.
        assert os.environ.get("DATABASE_URL", "").startswith("sqlite://"), (
            "SAFETY ABORT: DATABASE_URL is not SQLite!"
        )
        self.app = create_app()
        self.app.config["TESTING"] = True
        assert str(self.app.config["SQLALCHEMY_DATABASE_URI"]).startswith("sqlite://"), (
            "SAFETY ABORT: SQLALCHEMY_DATABASE_URI is not SQLite!"
        )
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.drop_all()
        db.create_all()
        response_cache.clear()
        reset_rate_limits()
        self._seed_fixtures()

        # Mock Firebase token verification: token == "tok:<firebase_uid>"
        def _fake_verify(token, clock_skew_seconds=0):
            if not token.startswith("tok:"):
                raise ValueError("Invalid test token")
            uid = token.split("tok:", 1)[1]
            user = User.query.filter_by(firebase_uid=uid).first()
            return {
                "uid": uid,
                "email": user.email if user else f"{uid}@test.edu",
                "name": user.name if user else uid,
            }

        self._fb_patcher = patch("firebase_admin.auth.verify_id_token", side_effect=_fake_verify)
        self._fb_patcher.start()

    def tearDown(self):
        self._fb_patcher.stop()
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def auth_header(self, user):
        return {"Authorization": f"Bearer tok:{user.firebase_uid}"}

    def _seed_fixtures(self):
        self.college_a = College(name="Alpha College", location="City A", status="APPROVED", is_verified=True)
        self.college_b = College(name="Beta College", location="City B", status="APPROVED", is_verified=True)
        db.session.add_all([self.college_a, self.college_b])
        db.session.flush()

        self.admin_platform = User(
            name="Platform Admin", email="prathamkumarhr@gmail.com",
            password_hash="FIREBASE_AUTH", firebase_uid="uid-platform",
            role="PLATFORM_ADMIN", is_active=True,
        )
        self.admin_a = User(
            name="Admin A", email="admina@alpha.edu",
            password_hash="FIREBASE_AUTH", firebase_uid="uid-admin-a",
            role="COLLEGE_ADMIN", college_id=self.college_a.id, is_active=True,
        )
        self.admin_b = User(
            name="Admin B", email="adminb@beta.edu",
            password_hash="FIREBASE_AUTH", firebase_uid="uid-admin-b",
            role="COLLEGE_ADMIN", college_id=self.college_b.id, is_active=True,
        )
        self.coord_a1 = User(
            name="Coord A1", email="coorda1@alpha.edu",
            password_hash="FIREBASE_AUTH", firebase_uid="uid-coord-a1",
            role="CLUB_COORDINATOR", college_id=self.college_a.id, is_active=True,
        )
        self.coord_a2 = User(
            name="Coord A2", email="coorda2@alpha.edu",
            password_hash="FIREBASE_AUTH", firebase_uid="uid-coord-a2",
            role="CLUB_COORDINATOR", college_id=self.college_a.id, is_active=True,
        )
        self.coord_b = User(
            name="Coord B", email="coordb@beta.edu",
            password_hash="FIREBASE_AUTH", firebase_uid="uid-coord-b",
            role="CLUB_COORDINATOR", college_id=self.college_b.id, is_active=True,
        )
        self.student_a = User(
            name="Student A", email="studenta@alpha.edu",
            password_hash="FIREBASE_AUTH", firebase_uid="uid-student-a",
            role="STUDENT", college_id=self.college_a.id, is_active=True,
        )
        self.student_b = User(
            name="Student B", email="studentb@beta.edu",
            password_hash="FIREBASE_AUTH", firebase_uid="uid-student-b",
            role="STUDENT", college_id=self.college_b.id, is_active=True,
        )
        db.session.add_all([
            self.admin_platform, self.admin_a, self.admin_b,
            self.coord_a1, self.coord_a2, self.coord_b,
            self.student_a, self.student_b,
        ])
        db.session.flush()

        self.club_a1 = Club(
            name="Alpha Robotics", category="Technical", status="APPROVED",
            college_id=self.college_a.id, coordinator_id=self.coord_a1.id,
        )
        self.club_b = Club(
            name="Beta Music", category="Cultural", status="APPROVED",
            college_id=self.college_b.id, coordinator_id=self.coord_b.id,
        )
        db.session.add_all([self.club_a1, self.club_b])
        db.session.flush()

        self.coord_a1.club_id = self.club_a1.id
        self.coord_a2.club_id = self.club_a1.id
        self.coord_b.club_id = self.club_b.id
        db.session.add(ClubCoordinator(club_id=self.club_a1.id, user_id=self.coord_a1.id, is_primary=True))
        db.session.add(ClubCoordinator(club_id=self.club_a1.id, user_id=self.coord_a2.id, is_primary=False))
        db.session.add(ClubCoordinator(club_id=self.club_b.id, user_id=self.coord_b.id, is_primary=True))

        tomorrow = date.today() + timedelta(days=2)
        self.event_intra_a = Event(
            title="Alpha Secret Intra Hack", category="Technical", venue="Hall A",
            event_date=tomorrow, status="UPCOMING", event_scope="INTRA",
            college_id=self.college_a.id, club_id=self.club_a1.id,
            created_by=self.coord_a1.id, registration_fee=0,
        )
        self.event_inter_a = Event(
            title="Alpha Open Inter Fest", category="Technical", venue="Main Ground",
            event_date=tomorrow, status="UPCOMING", event_scope="INTER",
            college_id=self.college_a.id, club_id=self.club_a1.id,
            created_by=self.coord_a1.id, registration_fee=0,
        )
        self.event_intra_b = Event(
            title="Beta Music Night", category="Cultural", venue="Auditorium B",
            event_date=tomorrow, status="UPCOMING", event_scope="INTRA",
            college_id=self.college_b.id, club_id=self.club_b.id,
            created_by=self.coord_b.id, registration_fee=0,
        )
        db.session.add_all([self.event_intra_a, self.event_inter_a, self.event_intra_b])
        db.session.flush()

        self.reg_a = EventRegistration(
            event_id=self.event_intra_a.id, student_id=self.student_a.id,
            status="VERIFIED", payment_amount=0,
        )
        self.team_a = TeamRegistration(
            event_id=self.event_intra_a.id, team_name="Team Alpha",
            leader_id=self.student_a.id, status="PENDING",
            payment_status="FREE", leader_payment_status="FREE",
        )
        db.session.add_all([self.reg_a, self.team_a])
        db.session.commit()
