"""Tests for N+1 query elimination, pagination limits, and cache invalidation."""
import unittest
from datetime import date, timedelta
from sqlalchemy import event as sa_event

from test_base import EventHubTestCase
from extensions import db
from models import College, Event, Notification
from utils.cache import response_cache


class TestPerfPaginationAndCache(EventHubTestCase):
    def _count_queries(self, fn):
        queries = []

        def _listener(conn, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        sa_event.listen(db.engine, "before_cursor_execute", _listener)
        try:
            result = fn()
        finally:
            sa_event.remove(db.engine, "before_cursor_execute", _listener)
        return result, len(queries)

    def test_public_events_constant_query_count_no_n_plus_one(self):
        # Add 15 extra INTER events
        for i in range(15):
            db.session.add(Event(
                title=f"Bulk Event {i}", category="Technical", venue="Hall",
                event_date=date.today() + timedelta(days=3), status="UPCOMING",
                event_scope="INTER", college_id=self.college_a.id,
                club_id=self.club_a1.id, registration_fee=0,
            ))
        db.session.commit()
        response_cache.clear()

        resp, qcount = self._count_queries(lambda: self.client.get("/api/public/events?per_page=50"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.get_json()["events"]), 16)  # 1 seeded INTER + 15 bulk
        # Without batching this would be 1 + 16*3 = 49+ queries; with batching <= 6
        self.assertLessEqual(qcount, 8, f"Expected <= 8 SQL queries, got {qcount}")

    def test_public_colleges_constant_query_count_no_n_plus_one(self):
        for i in range(12):
            db.session.add(College(name=f"College {i}", location="City", status="APPROVED"))
        db.session.commit()
        response_cache.clear()

        resp, qcount = self._count_queries(lambda: self.client.get("/api/public/colleges?per_page=50"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.get_json()), 14)  # 2 seeded + 12 bulk
        # Without batching this would be 1 + 14*4 = 57 queries; with batching <= 7
        self.assertLessEqual(qcount, 8, f"Expected <= 8 SQL queries, got {qcount}")

    def test_pagination_enforces_max_page_size(self):
        for i in range(5):
            db.session.add(Notification(user_id=self.student_a.id, title=f"N{i}", message="hi", type="INFO"))
        db.session.commit()

        # Huge limit gets clamped to 100
        r = self.client.get("/api/notifications?per_page=9999", headers=self.auth_header(self.student_a))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("X-Per-Page"), "100")
        self.assertEqual(r.headers.get("X-Total-Count"), "5")

        # Page size 2 slices properly
        r2 = self.client.get("/api/notifications?page=2&per_page=2", headers=self.auth_header(self.student_a))
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(len(r2.get_json()["notifications"]), 2)
        self.assertEqual(r2.headers.get("X-Page"), "2")
        self.assertEqual(r2.headers.get("X-Total-Pages"), "3")

        # Public events also clamps max per_page to 100
        r3 = self.client.get("/api/public/events?limit=5000")
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(r3.headers.get("X-Per-Page"), "100")

    def test_cache_invalidated_on_write(self):
        # Warm cache
        r1 = self.client.get("/api/public/events")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(len(r1.get_json()["events"]), 1)

        # Admin creates a new INTER event via API
        r_create = self.client.post(
            "/api/club/events",
            json={
                "title": "Fresh Cached Bust Event",
                "venue": "Main Arena",
                "eventDate": (date.today() + timedelta(days=5)).isoformat(),
                "eventScope": "INTER",
            },
            headers=self.auth_header(self.coord_a1),
        )
        self.assertEqual(r_create.status_code, 201)

        # Public listing reflects the write immediately (no stale cache)
        r2 = self.client.get("/api/public/events")
        titles = [e["title"] for e in r2.get_json()["events"]]
        self.assertIn("Fresh Cached Bust Event", titles)


if __name__ == "__main__":
    unittest.main()
