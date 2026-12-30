"""
Tests that cancelling and retrying payment uploads cannot create duplicate
registration or payment records, and cannot overwrite an already-verified payment.
"""
import io
from datetime import date, timedelta
from unittest.mock import patch

from sqlalchemy.exc import IntegrityError

from test_base import EventHubTestCase
from extensions import db
from models import Event, EventRegistration, TeamRegistration, TeamMember


def _fake_png(name="proof.png"):
    # Minimal valid PNG header bytes
    data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    return (io.BytesIO(data), name)


class TestPaymentRetryIdempotency(EventHubTestCase):
    def setUp(self):
        super().setUp()
        self.paid_event = Event(
            title="Paid Hackathon",
            category="Technical",
            venue="Auditorium",
            event_date=date.today() + timedelta(days=5),
            status="UPCOMING",
            event_scope="INTER",
            college_id=self.college_a.id,
            club_id=self.club_a1.id,
            created_by=self.coord_a1.id,
            registration_fee=250,
            registration_type="BOTH",
        )
        db.session.add(self.paid_event)
        db.session.commit()

    @patch("routes.registration.save_file", return_value="/private/proof-1.png")
    def test_submit_payment_retry_returns_409_without_duplicate(self, mock_save):
        headers = self.auth_header(self.student_a)
        res1 = self.client.post(
            f"/api/student/events/{self.paid_event.id}/submit-payment",
            data={"paymentRef": "TXN111111111111", "screenshot": _fake_png()},
            headers=headers,
            content_type="multipart/form-data",
        )
        self.assertEqual(res1.status_code, 201)

        # Simulate client aborting mid-flight after server received upload, then retrying
        res2 = self.client.post(
            f"/api/student/events/{self.paid_event.id}/submit-payment",
            data={"paymentRef": "TXN222222222222", "screenshot": _fake_png("retry.png")},
            headers=headers,
            content_type="multipart/form-data",
        )
        self.assertEqual(res2.status_code, 409)
        self.assertEqual(mock_save.call_count, 1)

        regs = EventRegistration.query.filter_by(
            event_id=self.paid_event.id, student_id=self.student_a.id
        ).all()
        self.assertEqual(len(regs), 1)
        self.assertEqual(regs[0].payment_ref, "TXN111111111111")

    def test_unique_constraint_blocks_duplicate_event_student_rows(self):
        r1 = EventRegistration(
            event_id=self.paid_event.id,
            student_id=self.student_a.id,
            status="PENDING",
            payment_amount=250,
            payment_ref="TXN1",
        )
        r2 = EventRegistration(
            event_id=self.paid_event.id,
            student_id=self.student_a.id,
            status="PENDING",
            payment_amount=250,
            payment_ref="TXN2",
        )
        db.session.add(r1)
        db.session.commit()
        db.session.add(r2)
        with self.assertRaises(IntegrityError):
            db.session.commit()
        db.session.rollback()

    @patch("routes.registration.save_file", return_value="/private/proof-race.png")
    def test_submit_payment_returns_409_on_integrity_error_race(self, _mock_save):
        headers = self.auth_header(self.student_a)
        original_commit = db.session.commit

        def _commit_with_race():
            # Simulate a concurrent request losing the unique_event_student race
            raise IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed"))

        with patch.object(db.session, "commit", side_effect=_commit_with_race):
            res = self.client.post(
                f"/api/student/events/{self.paid_event.id}/submit-payment",
                data={"paymentRef": "TXNRACE123456", "screenshot": _fake_png()},
                headers=headers,
                content_type="multipart/form-data",
            )
        db.session.commit = original_commit
        self.assertEqual(res.status_code, 409)
        count = EventRegistration.query.filter_by(
            event_id=self.paid_event.id, student_id=self.student_a.id
        ).count()
        self.assertEqual(count, 0)

    @patch("routes.team_registration.save_file", return_value="/private/team-proof.png")
    def test_team_confirm_payment_retry_updates_in_place_without_duplicate(self, _mock_save):
        team = TeamRegistration(
            event_id=self.paid_event.id,
            team_name="Byte Squad",
            leader_id=self.student_a.id,
            status="AWAITING_PAYMENT",
            payment_status="PENDING",
            leader_payment_status="UNPAID",
        )
        db.session.add(team)
        db.session.flush()
        member = TeamMember(
            team_id=team.id,
            user_id=self.student_b.id,
            invited_name=self.student_b.name,
            invited_email=self.student_b.email,
            status="ACCEPTED",
            payment_status="UNPAID",
        )
        db.session.add(member)
        db.session.commit()

        headers = self.auth_header(self.student_a)
        res1 = self.client.post(
            f"/api/team/{team.id}/confirm-payment",
            data={"paymentRef": "TEAMREF111", "screenshot": _fake_png()},
            headers=headers,
            content_type="multipart/form-data",
        )
        self.assertEqual(res1.status_code, 200)

        res2 = self.client.post(
            f"/api/team/{team.id}/confirm-payment",
            data={"paymentRef": "TEAMREF222", "screenshot": _fake_png("retry.png")},
            headers=headers,
            content_type="multipart/form-data",
        )
        self.assertEqual(res2.status_code, 200)

        teams = TeamRegistration.query.filter_by(event_id=self.paid_event.id).all()
        self.assertEqual(len(teams), 1)
        self.assertEqual(teams[0].leader_payment_ref, "TEAMREF222")
        self.assertEqual(teams[0].leader_payment_status, "PENDING")
        # Official registrations aren't created prematurely or duplicated
        self.assertEqual(
            EventRegistration.query.filter_by(event_id=self.paid_event.id).count(), 0
        )

    @patch("routes.team_registration.save_file", return_value="/private/team-proof.png")
    def test_team_confirm_payment_refuses_overwrite_when_already_paid(self, _mock_save):
        team = TeamRegistration(
            event_id=self.paid_event.id,
            team_name="Paid Squad",
            leader_id=self.student_a.id,
            status="PARTIALLY_PAID",
            payment_status="PENDING",
            leader_payment_status="PAID",
            leader_payment_ref="VERIFIED123",
        )
        db.session.add(team)
        db.session.flush()
        member = TeamMember(
            team_id=team.id,
            user_id=self.student_b.id,
            invited_name=self.student_b.name,
            invited_email=self.student_b.email,
            status="ACCEPTED",
            payment_status="UNPAID",
        )
        db.session.add(member)
        db.session.commit()

        res = self.client.post(
            f"/api/team/{team.id}/confirm-payment",
            data={"paymentRef": "OVERWRITE999", "screenshot": _fake_png()},
            headers=self.auth_header(self.student_a),
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 409)
        db.session.refresh(team)
        self.assertEqual(team.leader_payment_status, "PAID")
        self.assertEqual(team.leader_payment_ref, "VERIFIED123")
