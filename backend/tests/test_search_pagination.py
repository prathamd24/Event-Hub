"""Tests verifying server-side search finds items beyond page 1 and exposes CORS pagination headers."""
import unittest
from datetime import date, timedelta

from test_base import EventHubTestCase
from extensions import db
from models import College, Event


class TestSearchAcrossPagination(EventHubTestCase):
    def test_search_colleges_finds_item_beyond_first_page(self):
        for i in range(25):
            db.session.add(College(name=f"Filler Institute {i:02d}", location="Town", status="APPROVED"))
        db.session.add(College(name="Zebra Quantum University", location="Hyderabad", status="APPROVED"))
        db.session.commit()

        # Page 1 without search only has 20 items (Zebra is on page 2)
        p1 = self.client.get("/api/public/colleges?page=1&per_page=20")
        self.assertEqual(p1.status_code, 200)
        self.assertEqual(len(p1.get_json()), 20)
        self.assertEqual(p1.headers.get("X-Total-Pages"), "2")
        self.assertNotIn("Zebra Quantum University", [c["name"] for c in p1.get_json()])

        # Server-side search finds Zebra even though it's past page 1
        s = self.client.get("/api/public/colleges?q=Zebra")
        self.assertEqual(s.status_code, 200)
        names = [c["name"] for c in s.get_json()]
        self.assertEqual(names, ["Zebra Quantum University"])

    def test_search_events_finds_item_beyond_first_page(self):
        for i in range(25):
            db.session.add(Event(
                title=f"Early Event {i:02d}", category="Technical", venue="Hall",
                event_date=date.today() + timedelta(days=2), status="UPCOMING",
                event_scope="INTER", college_id=self.college_a.id, club_id=self.club_a1.id,
            ))
        db.session.add(Event(
            title="Midnight Astrophysics Gala", category="Cultural", venue="Observatory",
            event_date=date.today() + timedelta(days=60), status="UPCOMING",
            event_scope="INTER", college_id=self.college_a.id, club_id=self.club_a1.id,
        ))
        db.session.commit()

        p1 = self.client.get("/api/public/events?page=1&per_page=20")
        self.assertEqual(p1.status_code, 200)
        self.assertEqual(len(p1.get_json()["events"]), 20)
        self.assertNotIn("Midnight Astrophysics Gala", [e["title"] for e in p1.get_json()["events"]])

        s = self.client.get("/api/public/events?q=Astrophysics&category=Cultural")
        self.assertEqual(s.status_code, 200)
        titles = [e["title"] for e in s.get_json()["events"]]
        self.assertEqual(titles, ["Midnight Astrophysics Gala"])

    def test_cors_exposes_pagination_headers(self):
        r = self.client.get(
            "/api/public/colleges",
            headers={"Origin": "https://event-hub-8fe51.web.app"},
        )
        exposed = r.headers.get("Access-Control-Expose-Headers", "")
        self.assertIn("X-Total-Pages", exposed)
        self.assertIn("X-Total-Count", exposed)


if __name__ == "__main__":
    unittest.main()

