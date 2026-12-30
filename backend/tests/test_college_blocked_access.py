"""
Tests college status enforcement for BOTH College Admin AND Club Coordinator:
- PENDING / REJECTED / SUSPENDED block dashboard/action endpoints (403 blocked=True, real reason)
- /api/auth/me still returns 200 with real collegeStatus & collegeBlocked (no reload loop)
- /api/public/* stays accessible
- /api/auth/login and /api/auth/google-login return 403 blocked=True with real status
- Re-approving restores full access immediately
"""
from test_base import EventHubTestCase
from extensions import db


class TestCollegeBlockedAccess(EventHubTestCase):
    def _set_status(self, status):
        pa = self.auth_header(self.admin_platform)
        if status == "APPROVED":
            r = self.client.put(f"/api/platform-admin/colleges/{self.college_a.id}/approve", headers=pa)
        elif status == "REJECTED":
            r = self.client.put(f"/api/platform-admin/colleges/{self.college_a.id}/reject", headers=pa)
        elif status == "SUSPENDED":
            r = self.client.put(f"/api/platform-admin/colleges/{self.college_a.id}/suspend", headers=pa)
        else:
            r = self.client.put(f"/api/platform-admin/colleges/{self.college_a.id}", json={"status": status}, headers=pa)
        self.assertEqual(r.status_code, 200)

    def test_ca_and_cc_blocked_on_pending_rejected_suspended_and_restored_on_approved(self):
        ca_headers = self.auth_header(self.admin_a)
        cc_headers = self.auth_header(self.coord_a1)

        for status in ("PENDING", "REJECTED", "SUSPENDED"):
            self._set_status(status)

            # /api/auth/me returns 200 with real server status (no loop, allows public browsing + logout)
            me_ca = self.client.get("/api/auth/me", headers=ca_headers)
            self.assertEqual(me_ca.status_code, 200)
            self.assertTrue(me_ca.get_json()["collegeBlocked"])
            self.assertEqual(me_ca.get_json()["collegeStatus"], status)

            me_cc = self.client.get("/api/auth/me", headers=cc_headers)
            self.assertEqual(me_cc.status_code, 200)
            self.assertTrue(me_cc.get_json()["collegeBlocked"])
            self.assertEqual(me_cc.get_json()["collegeStatus"], status)

            # Login & google-login return 403 blocked=True with real status
            for login_path, body in (
                ("/api/auth/login", {}),
                ("/api/auth/google-login", {"idToken": f"tok:{self.admin_a.firebase_uid}"}),
            ):
                r_ca = self.client.post(login_path, json=body, headers=ca_headers)
                self.assertEqual(r_ca.status_code, 403)
                self.assertTrue(r_ca.get_json()["blocked"])
                self.assertEqual(r_ca.get_json()["reason"], status)

            r_cc_login = self.client.post("/api/auth/login", headers=cc_headers)
            self.assertEqual(r_cc_login.status_code, 403)
            self.assertTrue(r_cc_login.get_json()["blocked"])
            self.assertEqual(r_cc_login.get_json()["reason"], status)

            # Protected dashboard APIs MUST refuse both CA and CC
            ca_dash = self.client.get("/api/college-admin/stats", headers=ca_headers)
            self.assertEqual(ca_dash.status_code, 403)
            self.assertTrue(ca_dash.get_json()["blocked"])
            self.assertEqual(ca_dash.get_json()["reason"], status)

            cc_dash = self.client.get("/api/club/events", headers=cc_headers)
            self.assertEqual(cc_dash.status_code, 403)
            self.assertTrue(cc_dash.get_json()["blocked"])
            self.assertEqual(cc_dash.get_json()["reason"], status)

            # Public pages stay accessible
            self.assertEqual(self.client.get("/api/public/events").status_code, 200)
            self.assertEqual(self.client.get("/api/public/colleges").status_code, 200)

        # APPROVED restores access cleanly for both CA and CC
        self._set_status("APPROVED")
        me_ca = self.client.get("/api/auth/me", headers=ca_headers)
        self.assertEqual(me_ca.status_code, 200)
        self.assertFalse(me_ca.get_json()["collegeBlocked"])
        self.assertEqual(me_ca.get_json()["collegeStatus"], "APPROVED")

        me_cc = self.client.get("/api/auth/me", headers=cc_headers)
        self.assertEqual(me_cc.status_code, 200)
        self.assertFalse(me_cc.get_json()["collegeBlocked"])
        self.assertEqual(me_cc.get_json()["collegeStatus"], "APPROVED")

        self.assertEqual(self.client.get("/api/college-admin/stats", headers=ca_headers).status_code, 200)
        self.assertEqual(self.client.get("/api/club/events", headers=cc_headers).status_code, 200)
