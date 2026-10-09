"""
utils/logging_utils.py
----------------------
Structured JSON logging + activity-log helper.

Usage (structured logger):
    from utils.logging_utils import logger
    logger.info("event_registered", user_id=42, event_id=7)
    logger.error("db_query_failed", error=str(e), route="/api/events")

Usage (activity log — unchanged):
    from utils.logging_utils import log_activity
    log_activity(club_id=..., actor_id=..., action="EVENT_CREATED", details="...")
"""

import json
import time
import traceback
from datetime import datetime, timezone


# ── Structured JSON Logger ──────────────────────────────────────────────────

class _StructuredLogger:
    """
    Minimal structured logger that emits newline-delimited JSON to stdout.
    No external dependencies — uses only the standard library.

    Each line looks like:
        {"ts":"2026-10-09T12:00:00Z","level":"INFO","msg":"event_registered","user_id":42}
    """

    def _emit(self, level: str, msg: str, **kwargs):
        record = {
            "ts":    datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": level,
            "msg":   msg,
        }
        record.update(kwargs)
        print(json.dumps(record, default=str), flush=True)

    def info(self, msg: str, **kwargs):
        self._emit("INFO", msg, **kwargs)

    def warning(self, msg: str, **kwargs):
        self._emit("WARNING", msg, **kwargs)

    def error(self, msg: str, **kwargs):
        self._emit("ERROR", msg, **kwargs)

    def debug(self, msg: str, **kwargs):
        self._emit("DEBUG", msg, **kwargs)


# Singleton — import and use directly:  from utils.logging_utils import logger
logger = _StructuredLogger()


# ── Request-level timing middleware helper ──────────────────────────────────

def log_request_start():
    """
    Call at the start of a request to record a start timestamp on flask.g.
    Register with: app.before_request(log_request_start)
    """
    import flask
    flask.g._req_start = time.perf_counter()


def log_request_end(response):
    """
    Call at the end of a request to emit a structured access log line.
    Register with: app.after_request(log_request_end)
    """
    import flask
    start = getattr(flask.g, '_req_start', None)
    duration_ms = round((time.perf_counter() - start) * 1000, 2) if start else None

    logger.info(
        "http_request",
        method=flask.request.method,
        path=flask.request.path,
        status=response.status_code,
        duration_ms=duration_ms,
        ip=flask.request.remote_addr,
    )
    return response


def log_unhandled_exception(e):
    """
    Call in Flask error handlers to emit a full structured error log.
    """
    logger.error(
        "unhandled_exception",
        error=str(e),
        traceback=traceback.format_exc(),
    )


# ── Activity Log helper (unchanged from original) ───────────────────────────

from extensions import db
from models import ActivityLog, Notification, ClubCoordinator, Club


def log_activity(club_id=None, college_id=None, actor_id=None, action="", details=""):
    """
    Persists an ActivityLog row and fan-outs notifications to all club coordinators
    (excluding the actor themselves).
    """
    try:
        # Resolve college_id from club if not provided
        resolved_college_id = college_id
        if club_id and not resolved_college_id:
            club = Club.query.get(club_id)
            if club:
                resolved_college_id = club.college_id

        log = ActivityLog(
            club_id=club_id,
            college_id=resolved_college_id,
            actor_id=actor_id,
            action=action,
            details=details
        )
        db.session.add(log)

        # Notify all coordinators of this club (except the actor themselves)
        if club_id:
            icon = "🔔"
            if "EVENT" in action.upper():
                icon = "📅"
            elif "CLUB" in action.upper():
                icon = "🏛️"
            elif "BROADCAST" in action.upper():
                icon = "📢"
            elif "REGISTRATION" in action.upper():
                icon = "✍️"

            readable_action = action.replace("_", " ").title()
            coords = ClubCoordinator.query.filter_by(club_id=club_id).all()
            for coord in coords:
                if coord.user_id == actor_id:
                    continue  # Don't notify the person who made the change
                notif = Notification(
                    user_id=coord.user_id,
                    title=f"{icon} Club Activity: {readable_action}",
                    message=details or readable_action,
                    type="ACTIVITY",
                    link="/club/dashboard",
                    is_read=False
                )
                db.session.add(notif)

    except Exception as e:
        logger.error("log_activity_failed", error=str(e))
