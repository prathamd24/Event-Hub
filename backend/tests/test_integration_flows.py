"""Integration tests covering signup, login, event registration, payment validation, teams, health, and metrics."""
import io
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from test_base import EventHubTestCase
from extensions import db
from models import Event, EventRegistration, TeamRegistration, User
from utils.metrics import latency_tracker


# Minimal valid 1x1 PNG bytes (passes magic-byte validation)
VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


class TestIntegrationFlows(EventHubTestCase):
    def setUp(self):
        super().setUp()
        latency_tracker.reset()

    def test_health_endpoint(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["db"], "ok")

    def test_metrics_requires_platform_admin(self):
        r = self.client.get("/api/platform-admin/metrics")
        self.assertEqual(r.status_code, 401)
        r = self.client.get("/api/platform-admin/metrics", headers=self.auth_header(self.student_a))
        self.assertEqual(r.status_code, 403)
        r = self.client.get("/api/platform-admin/metrics", headers=self.auth_header(self.admin_platform))
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertIn("routes", data)
        self.assertIn("windowSeconds", data)

    def test_signup_and_login_flow(self):
        # Register new student
        r = self.client.post(
            "/api/auth/register",
            json={
                "name": "New Student",
                "collegeId": self.college_a.id,
                "rollNumber": "CS-999",
                "department": "CSE",
            },
            headers={"Authorization": "Bearer tok:uid-new-student"},
        )
        self.assertEqual(r.status_code, 201)
        created = User.query.filter_by(firebase_uid="uid-new-student").first()
        self.assertIsNotNone(created)
        self.assertEqual(created.role, "STUDENT")

        # Duplicate registration blocked
        r_dup = self.client.post(
            "/api/auth/register",
            json={"name": "New Student", "collegeId": self.college_a.id},
            headers={"Authorization": "Bearer tok:uid-new-student"},
        )
        self.assertEqual(r_dup.status_code, 409)

        # Login returns user profile
        r_login = self.client.post("/api/auth/login", headers=self.auth_header(created))
        self.assertEqual(r_login.status_code, 200)
        self.assertEqual(r_login.get_json()["user"]["email"], created.email)

    def test_event_registration_and_duplicate_block(self):
        # Register student_b for open INTER event
        r = self.client.post(
            f"/api/student/events/{self.event_inter_a.id}/register",
            json={},
            headers=self.auth_header(self.student_b),
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["registration"]["status"], "VERIFIED")

        # Duplicate blocked with 409
        r_dup = self.client.post(
            f"/api/student/events/{self.event_inter_a.id}/register",
            json={},
            headers=self.auth_header(self.student_b),
        )
        self.assertEqual(r_dup.status_code, 409)

    def test_paid_event_payment_rejects_fake_image_and_accepts_valid_png(self):
        paid_event = Event(
            title="Paid Workshop", category="Technical", venue="Lab 1",
            event_date=date.today() + timedelta(days=5), status="UPCOMING",
            event_scope="INTER", college_id=self.college_a.id,
            club_id=self.club_a1.id, registration_fee=199,
        )
        db.session.add(paid_event)
        db.session.commit()

        # Pre-check returns requiresPayment
        r_pre = self.client.post(
            f"/api/student/events/{paid_event.id}/register",
            json={},
            headers=self.auth_header(self.student_b),
        )
        self.assertEqual(r_pre.status_code, 200)
        self.assertTrue(r_pre.get_json()["requiresPayment"])

        # Reject disguised non-image file
        r_bad = self.client.post(
            f"/api/student/events/{paid_event.id}/submit-payment",
            data={
                "paymentRef": "TXN123",
                "screenshot": (io.BytesIO(b"not-a-real-image-script"), "fake.png"),
            },
            content_type="multipart/form-data",
            headers=self.auth_header(self.student_b),
        )
        self.assertEqual(r_bad.status_code, 400)

        # Accept valid PNG (mock save_file so we don't write files to disk)
        with patch("routes.registration.save_file", return_value="/uploads/payment_screenshots/test.png"):
            r_ok = self.client.post(
                f"/api/student/events/{paid_event.id}/submit-payment",
                data={
                    "paymentRef": "TXN999",
                    "screenshot": (io.BytesIO(VALID_PNG_BYTES), "receipt.png"),
                },
                content_type="multipart/form-data",
                headers=self.auth_header(self.student_b),
            )
        self.assertEqual(r_ok.status_code, 201)
        self.assertEqual(r_ok.get_json()["registration"]["status"], "PENDING")

    def test_team_create_and_accept_flow(self):
        team_event = Event(
            title="Team Hackathon", category="Technical", venue="Main Hall",
            event_date=date.today() + timedelta(days=4), status="UPCOMING",
            event_scope="INTER", college_id=self.college_a.id, club_id=self.club_a1.id,
            registration_fee=0, registration_type="TEAM", min_team_size=2, max_team_size=4,
        )
        db.session.add(team_event)
        db.session.commit()

        r_create = self.client.post(
            "/api/team/create",
            json={
                "eventId": team_event.id,
                "teamName": "Code Squad",
                "members": [{"name": "Student B", "email": self.student_b.email}],
            },
            headers=self.auth_header(self.student_a),
        )
        self.assertEqual(r_create.status_code, 201)
        team_id = r_create.get_json()["team"]["id"]
        member_id = r_create.get_json()["team"]["members"][0]["id"]

        # Wrong user (admin_a) cannot respond to student_b's invite
        r_wrong = self.client.put(
            f"/api/team/invites/{member_id}/respond",
            json={"action": "ACCEPT"},
            headers=self.auth_header(self.admin_a),
        )
        self.assertEqual(r_wrong.status_code, 403)

        # Student B accepts -> free team completes
        r_acc = self.client.put(
            f"/api/team/invites/{member_id}/respond",
            json={"action": "ACCEPT"},
            headers=self.auth_header(self.student_b),
        )
        self.assertEqual(r_acc.status_code, 200)
        self.assertEqual(r_acc.get_json()["teamStatus"], "COMPLETED")
        self.assertEqual(EventRegistration.query.filter_by(event_id=team_event.id).count(), 2)


if __name__ == "__main__":
    unittest.main()
