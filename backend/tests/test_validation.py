"""Tests for server-side input validation on registration and payment routes."""
import io
from datetime import date, timedelta
from unittest.mock import patch

from test_base import EventHubTestCase
from extensions import db
from models import Event, TeamRegistration, TeamMember
from utils.validators import (
    validate_payment_ref,
    validate_event_registration_payload,
    validate_register_payload,
)


def _fake_png():
    return (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32), "proof.png")


class TestValidators(EventHubTestCase):
    def setUp(self):
        super().setUp()
        self.paid_event = Event(
            title="Validated Paid Event",
            category="Technical",
            venue="Main Hall",
            event_date=date.today() + timedelta(days=3),
            status="UPCOMING",
            event_scope="INTER",
            college_id=self.college_a.id,
            club_id=self.club_a1.id,
            created_by=self.coord_a1.id,
            registration_fee=100,
            registration_type="BOTH",
        )
        db.session.add(self.paid_event)
        db.session.commit()

    def test_validate_payment_ref(self):
        ref, err = validate_payment_ref("  UPI-123456789012  ")
        self.assertIsNone(err)
        self.assertEqual(ref, "UPI-123456789012")

        for bad in (None, "", "   ", "123", "<script>", "a" * 65, "has space"):
            cleaned, err = validate_payment_ref(bad)
            self.assertIsNone(cleaned)
            self.assertTrue(err)

    def test_validate_register_payload(self):
        ok, err = validate_register_payload({
            "name": "Asha Verma",
            "collegeId": self.college_a.id,
            "phone": "+91 98765-43210",
        })
        self.assertIsNone(err)
        self.assertEqual(ok["name"], "Asha Verma")

        for bad in (
            "not-a-dict",
            {"name": "A", "collegeId": 1},
            {"name": "Valid Name", "collegeId": "abc"},
            {"name": "Valid Name", "collegeId": -5},
            {"name": "Valid Name"},
            {"name": "Valid Name", "collegeId": 1, "phone": "123"},
            {"name": "Valid Name", "collegeId": 1, "rollNumber": "x" * 51},
        ):
            res, err = validate_register_payload(bad)
            self.assertIsNone(res)
            self.assertTrue(err)

    def test_validate_event_registration_payload(self):
        ok, err = validate_event_registration_payload("Team One", '[{"name":"A"}]')
        self.assertIsNone(err)
        self.assertEqual(ok["teamName"], "Team One")
        self.assertEqual(len(ok["teamMembers"]), 1)

        _, err = validate_event_registration_payload("x" * 101, [])
        self.assertTrue(err)
        _, err = validate_event_registration_payload("Ok", "{bad json")
        self.assertTrue(err)
        _, err = validate_event_registration_payload("Ok", list(range(21)))
        self.assertTrue(err)

    def test_register_route_rejects_invalid_payload(self):
        with patch("firebase_admin.auth.verify_id_token", return_value={"uid": "uid-new", "email": "new@alpha.edu", "name": "New"}):
            res = self.client.post(
                "/api/auth/register",
                json={"name": "A", "collegeId": "not-an-int"},
                headers={"Authorization": "Bearer tok:uid-new"},
            )
        self.assertEqual(res.status_code, 400)

    @patch("routes.registration.save_file", return_value="/private/proof.png")
    def test_submit_payment_rejects_invalid_ref_and_malformed_team_json_before_upload(self, mock_save):
        headers = self.auth_header(self.student_a)
        r1 = self.client.post(
            f"/api/student/events/{self.paid_event.id}/submit-payment",
            data={"paymentRef": "12", "screenshot": _fake_png()},
            headers=headers,
            content_type="multipart/form-data",
        )
        self.assertEqual(r1.status_code, 400)

        r2 = self.client.post(
            f"/api/student/events/{self.paid_event.id}/submit-payment",
            data={"paymentRef": "TXNVALID12345", "teamMembers": "{not-json", "screenshot": _fake_png()},
            headers=headers,
            content_type="multipart/form-data",
        )
        self.assertEqual(r2.status_code, 400)
        self.assertEqual(mock_save.call_count, 0)

    @patch("routes.team_registration.save_file", return_value="/private/team.png")
    def test_team_confirm_payment_rejects_invalid_ref_before_upload(self, mock_save):
        team = TeamRegistration(
            event_id=self.paid_event.id,
            team_name="Check Squad",
            leader_id=self.student_a.id,
            status="AWAITING_PAYMENT",
            payment_status="PENDING",
            leader_payment_status="UNPAID",
        )
        db.session.add(team)
        db.session.flush()
        db.session.add(TeamMember(
            team_id=team.id,
            user_id=self.student_b.id,
            invited_name=self.student_b.name,
            invited_email=self.student_b.email,
            status="ACCEPTED",
            payment_status="UNPAID",
        ))
        db.session.commit()

        res = self.client.post(
            f"/api/team/{team.id}/confirm-payment",
            data={"paymentRef": "bad ref!", "screenshot": _fake_png()},
            headers=self.auth_header(self.student_a),
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(mock_save.call_count, 0)
