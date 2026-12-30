"""
Tests for college status lifecycle (PENDING -> APPROVED -> REJECTED -> SUSPENDED -> APPROVED)
and ensuring suspend/reject never clobber user.is_active, while separately deactivated
admins are NOT silently re-enabled on college approval.
"""
from test_base import EventHubTestCase
from extensions import db
from models import College, User


class TestCollegeStatusLifecycle(EventHubTestCase):
    def setUp(self):
        super().setUp()
        self.pending_admin = User(
            name="Pending CA",
            email="pendingca@gamma.edu",
            password_hash="FIREBASE_AUTH",
            firebase_uid="uid-pending-ca",
            role="COLLEGE_ADMIN",
            is_active=True,
        )
        db.session.add(self.pending_admin)
        db.session.flush()
        self.pending_college = College(
            name="Gamma Institute",
            location="City G",
            status="PENDING",
            is_verified=False,
            admin_id=self.pending_admin.id,
        )
        db.session.add(self.pending_college)
        db.session.flush()
        self.pending_admin.college_id = self.pending_college.id
        db.session.commit()

    def test_full_status_lifecycle_keeps_admin_active_flag_intact(self):
        pa = self.auth_header(self.admin_platform)
        cid = self.pending_college.id

        # PENDING -> APPROVED
        r = self.client.put(f"/api/platform-admin/colleges/{cid}/approve", headers=pa)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["college"]["status"], "APPROVED")
        self.assertTrue(r.get_json()["college"]["isVerified"])
        db.session.refresh(self.pending_admin)
        self.assertTrue(self.pending_admin.is_active)

        # APPROVED -> REJECTED
        r = self.client.put(f"/api/platform-admin/colleges/{cid}/reject", headers=pa)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["college"]["status"], "REJECTED")
        self.assertFalse(r.get_json()["college"]["isVerified"])
        db.session.refresh(self.pending_admin)
        self.assertTrue(self.pending_admin.is_active)

        # REJECTED -> APPROVED
        r = self.client.put(f"/api/platform-admin/colleges/{cid}/approve", headers=pa)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["college"]["status"], "APPROVED")
        db.session.refresh(self.pending_admin)
        self.assertTrue(self.pending_admin.is_active)

        # APPROVED -> SUSPENDED (must NOT flip admin.is_active to False)
        r = self.client.put(f"/api/platform-admin/colleges/{cid}/suspend", headers=pa)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["college"]["status"], "SUSPENDED")
        db.session.refresh(self.pending_admin)
        self.assertTrue(self.pending_admin.is_active)

        # SUSPENDED -> APPROVED again
        r = self.client.put(f"/api/platform-admin/colleges/{cid}/approve", headers=pa)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["college"]["status"], "APPROVED")
        self.assertTrue(r.get_json()["college"]["isVerified"])
        self.assertNotIn("adminStillInactive", r.get_json())

    def test_approve_does_not_silently_reactivate_separately_disabled_admin(self):
        self.pending_admin.is_active = False
        db.session.commit()

        r = self.client.put(
            f"/api/platform-admin/colleges/{self.pending_college.id}/approve",
            headers=self.auth_header(self.admin_platform),
        )
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertEqual(data["college"]["status"], "APPROVED")
        self.assertTrue(data.get("adminStillInactive"))
        self.assertIn("warning", data)
        db.session.refresh(self.pending_admin)
        self.assertFalse(self.pending_admin.is_active)
