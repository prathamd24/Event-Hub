"""RBAC, ownership, INTRA event isolation, and error-leak regression tests."""
import unittest
from test_base import EventHubTestCase
from extensions import db
from models import EventRegistration, TeamRegistration


class TestRBACAndSecurity(EventHubTestCase):
    # ── sync-event-statuses must require PLATFORM_ADMIN ────────────────────
    def test_sync_event_statuses_rejects_anonymous(self):
        resp = self.client.post("/api/admin/sync-event-statuses")
        self.assertEqual(resp.status_code, 401)

    def test_sync_event_statuses_rejects_student_and_college_admin(self):
        for user in (self.student_a, self.admin_a, self.coord_a1):
            resp = self.client.post("/api/admin/sync-event-statuses", headers=self.auth_header(user))
            self.assertEqual(resp.status_code, 403, f"Expected 403 for {user.role}")

    def test_sync_event_statuses_allows_platform_admin(self):
        resp = self.client.post("/api/admin/sync-event-statuses", headers=self.auth_header(self.admin_platform))
        self.assertEqual(resp.status_code, 200)

    # ── Delete/reset registrations enforce role + ownership ────────────────
    def test_delete_registration_blocks_wrong_user(self):
        # Student cannot delete
        r = self.client.delete(f"/api/registrations/{self.reg_a.id}", headers=self.auth_header(self.student_a))
        self.assertEqual(r.status_code, 403)
        # Other college's admin cannot delete
        r = self.client.delete(f"/api/registrations/{self.reg_a.id}", headers=self.auth_header(self.admin_b))
        self.assertEqual(r.status_code, 403)
        # Other club's coordinator cannot delete
        r = self.client.delete(f"/api/registrations/{self.reg_a.id}", headers=self.auth_header(self.coord_b))
        self.assertEqual(r.status_code, 403)
        # Registration still exists
        self.assertIsNotNone(db.session.get(EventRegistration, self.reg_a.id))

    def test_delete_registration_allows_owning_coordinator(self):
        r = self.client.delete(f"/api/registrations/{self.reg_a.id}", headers=self.auth_header(self.coord_a1))
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(db.session.get(EventRegistration, self.reg_a.id))

    def test_reset_all_registrations_blocks_wrong_college(self):
        r = self.client.delete(
            f"/api/events/{self.event_intra_a.id}/reset-all",
            headers=self.auth_header(self.admin_b),
        )
        self.assertEqual(r.status_code, 403)
        r = self.client.delete(
            f"/api/events/{self.event_intra_a.id}/reset-all",
            headers=self.auth_header(self.coord_b),
        )
        self.assertEqual(r.status_code, 403)
        self.assertEqual(EventRegistration.query.filter_by(event_id=self.event_intra_a.id).count(), 1)

    def test_reset_all_registrations_allows_owning_college_admin(self):
        r = self.client.delete(
            f"/api/events/{self.event_intra_a.id}/reset-all",
            headers=self.auth_header(self.admin_a),
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(EventRegistration.query.filter_by(event_id=self.event_intra_a.id).count(), 0)

    # ── Delete/reset teams enforce role + ownership ────────────────────────
    def test_delete_team_blocks_wrong_college_and_allows_owner(self):
        r = self.client.delete(f"/api/teams/{self.team_a.id}", headers=self.auth_header(self.admin_b))
        self.assertEqual(r.status_code, 403)
        r = self.client.delete(f"/api/teams/{self.team_a.id}", headers=self.auth_header(self.coord_b))
        self.assertEqual(r.status_code, 403)
        self.assertIsNotNone(db.session.get(TeamRegistration, self.team_a.id))

        r = self.client.delete(f"/api/teams/{self.team_a.id}", headers=self.auth_header(self.coord_a1))
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(db.session.get(TeamRegistration, self.team_a.id))

    def test_reset_all_teams_blocks_wrong_college(self):
        r = self.client.delete(
            f"/api/events/{self.event_intra_a.id}/reset-all-teams",
            headers=self.auth_header(self.admin_b),
        )
        self.assertEqual(r.status_code, 403)
        self.assertEqual(TeamRegistration.query.filter_by(event_id=self.event_intra_a.id).count(), 1)

    # ── Coordinator routes block cross-college access ──────────────────────
    def test_college_admin_cannot_access_other_college_club_coordinators(self):
        # GET
        r = self.client.get(
            f"/api/college-admin/clubs/{self.club_a1.id}/coordinators",
            headers=self.auth_header(self.admin_b),
        )
        self.assertEqual(r.status_code, 403)
        # POST
        r = self.client.post(
            f"/api/college-admin/clubs/{self.club_a1.id}/coordinators",
            json={"name": "Evil", "email": "evil@beta.edu", "password": "Password123!"},
            headers=self.auth_header(self.admin_b),
        )
        self.assertEqual(r.status_code, 403)
        # PUT
        r = self.client.put(
            f"/api/college-admin/clubs/{self.club_a1.id}/coordinators/{self.coord_a2.id}",
            json={"name": "Hacked"},
            headers=self.auth_header(self.admin_b),
        )
        self.assertEqual(r.status_code, 403)
        # DELETE
        r = self.client.delete(
            f"/api/college-admin/clubs/{self.club_a1.id}/coordinators/{self.coord_a2.id}",
            headers=self.auth_header(self.admin_b),
        )
        self.assertEqual(r.status_code, 403)
        # Also block updating a coordinator who doesn't belong to admin_a's club
        r = self.client.put(
            f"/api/college-admin/clubs/{self.club_a1.id}/coordinators/{self.coord_b.id}",
            json={"name": "Cross-club"},
            headers=self.auth_header(self.admin_a),
        )
        self.assertEqual(r.status_code, 403)

    def test_student_cannot_call_club_coordinator_role_endpoints(self):
        r = self.client.get("/api/club/roles", headers=self.auth_header(self.student_a))
        self.assertEqual(r.status_code, 403)
        r = self.client.post(
            "/api/club/broadcast",
            json={"message": "spam"},
            headers=self.auth_header(self.student_a),
        )
        self.assertEqual(r.status_code, 403)

    # ── INTRA events hidden from outsiders ─────────────────────────────────
    def test_intra_event_hidden_from_anonymous_and_other_college(self):
        # Anonymous GET single event
        r = self.client.get(f"/api/public/events/{self.event_intra_a.id}")
        self.assertEqual(r.status_code, 404)
        # Outsider student from college B
        r = self.client.get(
            f"/api/public/events/{self.event_intra_a.id}",
            headers=self.auth_header(self.student_b),
        )
        self.assertEqual(r.status_code, 404)
        # Same college student CAN view
        r = self.client.get(
            f"/api/public/events/{self.event_intra_a.id}",
            headers=self.auth_header(self.student_a),
        )
        self.assertEqual(r.status_code, 200)
        # Public INTER event visible to anonymous
        r = self.client.get(f"/api/public/events/{self.event_inter_a.id}")
        self.assertEqual(r.status_code, 200)

    def test_public_club_hides_intra_events_from_outsiders(self):
        r = self.client.get(f"/api/public/clubs/{self.club_a1.id}")
        self.assertEqual(r.status_code, 200)
        titles = [e["title"] for e in r.get_json()["events"]]
        self.assertIn("Alpha Open Inter Fest", titles)
        self.assertNotIn("Alpha Secret Intra Hack", titles)

    def test_outsider_student_cannot_register_for_intra_event(self):
        r = self.client.post(
            f"/api/student/events/{self.event_intra_a.id}/register",
            json={},
            headers=self.auth_header(self.student_b),
        )
        self.assertEqual(r.status_code, 403)
        r = self.client.post(
            "/api/student/register-event",
            json={"eventId": self.event_intra_a.id},
            headers=self.auth_header(self.student_b),
        )
        self.assertEqual(r.status_code, 403)


if __name__ == "__main__":
    unittest.main()
