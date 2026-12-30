"""
Tests for God Mode save endpoints:
- PUT /api/platform-admin/colleges/<id> (sharing status rules with approve/reject/suspend)
- PUT /api/platform-admin/clubs/<id>
- PUT /api/platform-admin/events/<id>
"""
from test_base import EventHubTestCase
from extensions import db


class TestGodModeSave(EventHubTestCase):
    def test_only_platform_admin_can_save_entities(self):
        for user in (self.admin_a, self.coord_a1, self.student_a):
            headers = self.auth_header(user)
            self.assertEqual(
                self.client.put(f"/api/platform-admin/colleges/{self.college_a.id}", json={"name": "Hack"}, headers=headers).status_code,
                403,
            )
            self.assertEqual(
                self.client.put(f"/api/platform-admin/clubs/{self.club_a1.id}", json={"name": "Hack"}, headers=headers).status_code,
                403,
            )
            self.assertEqual(
                self.client.put(f"/api/platform-admin/events/{self.event_intra_a.id}", json={"title": "Hack"}, headers=headers).status_code,
                403,
            )

        self.assertEqual(
            self.client.put(f"/api/platform-admin/colleges/{self.college_a.id}", json={"name": "Anon"}).status_code,
            401,
        )

    def test_college_save_validates_fields_and_follows_status_rules(self):
        pa = self.auth_header(self.admin_platform)
        cid = self.college_a.id

        # Validation failures
        self.assertEqual(self.client.put(f"/api/platform-admin/colleges/{cid}", json={"name": "  "}, headers=pa).status_code, 400)
        self.assertEqual(self.client.put(f"/api/platform-admin/colleges/{cid}", json={"website": "ftp://bad"}, headers=pa).status_code, 400)
        self.assertEqual(self.client.put(f"/api/platform-admin/colleges/{cid}", json={"status": "BOGUS"}, headers=pa).status_code, 400)

        # Valid edit + REJECTED clears isVerified
        r = self.client.put(
            f"/api/platform-admin/colleges/{cid}",
            json={"name": "Alpha University", "location": "New City", "website": "https://alpha.edu", "status": "REJECTED"},
            headers=pa,
        )
        self.assertEqual(r.status_code, 200)
        col = r.get_json()["college"]
        self.assertEqual(col["name"], "Alpha University")
        self.assertEqual(col["status"], "REJECTED")
        self.assertFalse(col["isVerified"])

        # Attach admin and verify SUSPENDED does NOT deactivate admin
        self.college_a.admin_id = self.admin_a.id
        db.session.commit()
        r = self.client.put(f"/api/platform-admin/colleges/{cid}", json={"status": "SUSPENDED"}, headers=pa)
        self.assertEqual(r.status_code, 200)
        db.session.refresh(self.admin_a)
        self.assertTrue(self.admin_a.is_active)

        # Manually deactivated admin is NOT silently reactivated via God Mode save
        self.admin_a.is_active = False
        db.session.commit()
        r = self.client.put(f"/api/platform-admin/colleges/{cid}", json={"status": "APPROVED"}, headers=pa)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.get_json().get("adminStillInactive"))
        self.assertIn("warning", r.get_json())
        db.session.refresh(self.admin_a)
        self.assertFalse(self.admin_a.is_active)

    def test_club_save_works_and_validates(self):
        pa = self.auth_header(self.admin_platform)
        self.assertEqual(self.client.put(f"/api/platform-admin/clubs/{self.club_a1.id}", json={"name": ""}, headers=pa).status_code, 400)
        self.assertEqual(self.client.put(f"/api/platform-admin/clubs/{self.club_a1.id}", json={"status": "INVALID"}, headers=pa).status_code, 400)

        r = self.client.put(
            f"/api/platform-admin/clubs/{self.club_a1.id}",
            json={"name": "Alpha AI Club", "category": "AI", "description": "Updated", "status": "SUSPENDED"},
            headers=pa,
        )
        self.assertEqual(r.status_code, 200)
        club = r.get_json()["club"]
        self.assertEqual(club["name"], "Alpha AI Club")
        self.assertEqual(club["status"], "SUSPENDED")

    def test_event_save_works_and_validates(self):
        pa = self.auth_header(self.admin_platform)
        self.assertEqual(self.client.put(f"/api/platform-admin/events/{self.event_intra_a.id}", json={"title": " "}, headers=pa).status_code, 400)
        self.assertEqual(self.client.put(f"/api/platform-admin/events/{self.event_intra_a.id}", json={"eventDate": "not-a-date"}, headers=pa).status_code, 400)
        self.assertEqual(self.client.put(f"/api/platform-admin/events/{self.event_intra_a.id}", json={"status": "WEIRD"}, headers=pa).status_code, 400)

        from datetime import date as _date
        today_str = _date.today().isoformat()
        r = self.client.put(
            f"/api/platform-admin/events/{self.event_intra_a.id}",
            json={"title": "Updated Hack", "venue": "Hall Z", "eventDate": today_str, "status": "ONGOING"},
            headers=pa,
        )
        self.assertEqual(r.status_code, 200)
        ev = r.get_json()["event"]
        self.assertEqual(ev["title"], "Updated Hack")
        self.assertEqual(ev["venue"], "Hall Z")
        self.assertEqual(ev["status"], "ONGOING")
        db.session.refresh(self.event_intra_a)
        self.assertEqual(self.event_intra_a.status, "ONGOING")
