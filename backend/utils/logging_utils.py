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
import re
import time
import traceback
import uuid
from datetime import datetime, timezone

_SENSITIVE_KEY_RE = re.compile(
    r'(password|passwd|secret|token|authorization|cookie|otp|email|phone|'
    r'upi_id|payment_ref|api_key|firebase_uid|credential|ssn|ip_address)',
    re.IGNORECASE,
)
_BEARER_RE = re.compile(r'Bearer\s+[A-Za-z0-9\-_\.=]+', re.IGNORECASE)
_EMAIL_RE = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
_REQ_ID_RE = re.compile(r'^[A-Za-z0-9\-_]{1,64}$')


def _redact(value, key: str = ""):
    if key and _SENSITIVE_KEY_RE.search(key):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {k: _redact(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact(v) for v in value]
    if isinstance(value, str):
        s = _BEARER_RE.sub("Bearer [REDACTED]", value)
        s = _EMAIL_RE.sub("[REDACTED_EMAIL]", s)
        return s
    return value


def get_request_id() -> str | None:
    try:
        import flask
        if flask.has_request_context():
            return getattr(flask.g, "_request_id", None)
    except Exception:
        pass
    return None


# ── Structured JSON Logger ──────────────────────────────────────────────────

class _StructuredLogger:
    """
    Minimal structured logger that emits newline-delimited JSON to stdout.
    No external dependencies — uses only the standard library.
    Automatically attaches request_id and redacts secrets/personal data.
    """

    def _emit(self, level: str, msg: str, **kwargs):
        record = {
            "ts":    datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": level,
            "msg":   _redact(msg),
        }
        req_id = get_request_id()
        if req_id and "request_id" not in kwargs:
            record["request_id"] = req_id
        for k, v in kwargs.items():
            record[k] = _redact(v, k)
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
    Call at the start of a request to assign a request ID and start timer.
    Register with: app.before_request(log_request_start)
    """
    import flask
    flask.g._req_start = time.perf_counter()
    incoming = flask.request.headers.get("X-Request-ID", "")
    flask.g._request_id = incoming if _REQ_ID_RE.match(incoming) else uuid.uuid4().hex


def log_request_end(response):
    """
    Call at the end of a request to emit a structured access log line
    (no passwords, tokens, emails, or raw client IPs).
    Register with: app.after_request(log_request_end)
    """
    import flask
    start = getattr(flask.g, '_req_start', None)
    duration_ms = round((time.perf_counter() - start) * 1000, 2) if start else None
    req_id = getattr(flask.g, '_request_id', None)
    if req_id:
        response.headers["X-Request-ID"] = req_id

    route_pattern = flask.request.url_rule.rule if flask.request.url_rule else flask.request.path
    if duration_ms is not None:
        try:
            from utils.metrics import latency_tracker
            latency_tracker.record(f"{flask.request.method} {route_pattern}", duration_ms)
        except Exception:
            pass

    logger.info(
        "http_request",
        method=flask.request.method,
        path=route_pattern,
        status=response.status_code,
        duration_ms=duration_ms,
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
