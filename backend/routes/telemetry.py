from flask import Blueprint, request, jsonify
from middleware.auth_middleware import get_jwt_identity, role_required
from extensions import db
from models import PlatformEvent, User, College
from datetime import datetime, timedelta
from sqlalchemy import text, func
import os
import json
import re
from utils.logging_utils import logger

ALLOWED_TELEMETRY_TABLES = {
    'colleges',
    'clubs',
    'events',
    'event_registrations',
    'team_registrations',
    'platform_events',
    'feedback',
}

_BANNED_SQL_KEYWORDS = re.compile(
    r'\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE|GRANT|REVOKE|'
    r'EXEC|EXECUTE|PRAGMA|ATTACH|DETACH|COPY|CALL|DO|SET|SHOW|EXPLAIN|'
    r'INTO|UNION|PG_SLEEP|PG_READ_FILE|PG_LS_DIR|PG_SHADOW|PG_CATALOG|'
    r'INFORMATION_SCHEMA|SQLITE_MASTER|LOAD_EXTENSION)\b',
    re.IGNORECASE,
)

_SENSITIVE_IDENTIFIERS = re.compile(
    r'\b(password_hash|firebase_uid|ip_address|payment_ref|payment_screenshot|'
    r'payment_screenshot_url|leader_payment_ref|leader_payment_screenshot|'
    r'admin_phone|phone|email|contact_email|upi_id|code|otps|users)\b',
    re.IGNORECASE,
)

_TABLE_REF_RE = re.compile(r'\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_\.]*)', re.IGNORECASE)


def validate_readonly_select(sql: str) -> tuple[bool, str, str]:
    """
    Strictly validate an AI-generated SQL query before execution.
    Returns (is_safe, sanitized_sql_or_empty, reason_if_blocked).
    """
    if not sql or not isinstance(sql, str):
        return False, "", "Empty SQL query."

    # Reject SQL comments (common bypass vector)
    if "--" in sql or "/*" in sql or "*/" in sql:
        return False, "", "SQL comments are not allowed."

    cleaned = sql.strip()
    # Allow at most a single trailing semicolon
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()
    if ";" in cleaned:
        return False, "", "Multiple SQL statements are not allowed."

    # Strip string literals before keyword/table inspection
    no_strings = re.sub(r"'(?:''|[^'])*'", "''", cleaned)

    if not re.match(r'^SELECT\b', no_strings, re.IGNORECASE):
        return False, "", "Only single SELECT queries are allowed."

    if _BANNED_SQL_KEYWORDS.search(no_strings):
        return False, "", "Query contains a forbidden SQL keyword."

    if _SENSITIVE_IDENTIFIERS.search(no_strings):
        return False, "", "Query references restricted tables or sensitive fields."

    tables = [t.split(".")[-1].lower() for t in _TABLE_REF_RE.findall(no_strings)]
    if not tables:
        return False, "", "Query must reference an allowlisted table."

    for tbl in tables:
        if tbl not in ALLOWED_TELEMETRY_TABLES:
            return False, "", f"Table '{tbl}' is not allowed."

    # Wrap query to guarantee a hard 100-row ceiling
    safe_sql = f"SELECT * FROM ({cleaned}) AS _eh_ask_result LIMIT 100"
    return True, safe_sql, ""

telemetry_bp = Blueprint('telemetry', __name__)

# ─── Helpers ────────────────────────────────────────────────────────────────

def _get_ip():
    x_forward = request.headers.get('X-Forwarded-For')
    if x_forward:
        return x_forward.split(',')[0].strip()
    return request.remote_addr


def _get_current_user_id():
    """Extract user_id from JWT if present, else None. Never raises."""
    try:
        return get_jwt_identity()
    except Exception:
        return None


# ─── POST /ingest — open endpoint, no auth required ─────────────────────────
@telemetry_bp.route('/ingest', methods=['POST'])
def ingest_event():
    """
    Accepts telemetry events from the frontend.
    Open to all (guests + logged-in users) so we can track everyone.
    Silently succeeds even on bad data.
    """
    from utils.rate_limit import check_rate_limit
    limit_resp = check_rate_limit("60/minute", scope="telemetry_ingest")
    if limit_resp:
        return limit_resp
    try:
        data = request.get_json(silent=True) or {}
        event_type  = str(data.get('event_type', 'UNKNOWN'))[:100]
        entity_type = str(data.get('entity_type', ''))[:50] if data.get('entity_type') else None
        entity_id   = int(data['entity_id']) if data.get('entity_id') else None
        college_id  = int(data['college_id']) if data.get('college_id') else None
        extra_data  = data.get('extra_data') if isinstance(data.get('extra_data'), dict) else {}
        user_id     = _get_current_user_id()

        ev = PlatformEvent(
            event_type  = event_type,
            entity_type = entity_type,
            entity_id   = entity_id,
            user_id     = user_id,
            college_id  = college_id,
            extra_data  = extra_data,
            ip_address  = _get_ip(),
        )
        db.session.add(ev)
        db.session.commit()
    except Exception:
        # silent fail — never let telemetry break the user experience
        pass

    return jsonify({'ok': True}), 201


@telemetry_bp.route('/client-error', methods=['POST'])
def report_client_error():
    """Accept non-personal browser crash reports and emit structured JSON logs."""
    from utils.rate_limit import check_rate_limit
    limit_resp = check_rate_limit("20/minute", scope="client_error")
    if limit_resp:
        return limit_resp

    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "Unknown client error"))[:1000]
    stack = str(data.get("stack", ""))[:2000]
    source = str(data.get("source", "browser"))[:64]
    route = str(data.get("route", ""))[:200]
    version = str(data.get("version", "unknown"))[:64]

    logger.error(
        "client_crash_report",
        source=source,
        route=route,
        app_version=version,
        error_message=message,
        stack_preview=stack,
    )
    return jsonify({"ok": True}), 202


# ─── GET /live-feed — PLATFORM_ADMIN only ───────────────────────────────────
@telemetry_bp.route('/live-feed', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def live_feed():
    """Return the 200 most recent platform events with enriched user info."""
    events = (
        PlatformEvent.query
        .order_by(PlatformEvent.timestamp.desc())
        .limit(200)
        .all()
    )
    return jsonify([e.to_dict() for e in events]), 200


# ─── GET /stats — PLATFORM_ADMIN only ───────────────────────────────────────
@telemetry_bp.route('/stats', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def get_stats():
    """
    Aggregated analytics (PostgreSQL-compatible).
    """
    try:
        now = datetime.utcnow()
        day7_ago  = now - timedelta(days=7)
        day14_ago = now - timedelta(days=14)

        by_type_rows = (
            db.session.query(
                PlatformEvent.event_type,
                func.count(PlatformEvent.id).label('count')
            )
            .filter(PlatformEvent.timestamp >= day7_ago)
            .group_by(PlatformEvent.event_type)
            .order_by(func.count(PlatformEvent.id).desc())
            .all()
        )
        events_by_type = [{'name': r.event_type, 'value': r.count} for r in by_type_rows]

        # PostgreSQL: DATE_TRUNC + TO_CHAR
        by_day_rows = db.session.execute(text("""
            SELECT TO_CHAR(DATE_TRUNC('day', timestamp), 'YYYY-MM-DD') as day, COUNT(*) as cnt
            FROM platform_events
            WHERE timestamp >= :since
            GROUP BY DATE_TRUNC('day', timestamp)
            ORDER BY day ASC
        """), {'since': day14_ago.isoformat()}).fetchall()
        events_by_day = [{'date': r[0], 'events': r[1]} for r in by_day_rows]

        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        total_today = PlatformEvent.query.filter(PlatformEvent.timestamp >= today_start).count()
        total_7d = PlatformEvent.query.filter(PlatformEvent.timestamp >= day7_ago).count()
        unique_users_7d = (
            db.session.query(func.count(func.distinct(PlatformEvent.user_id)))
            .filter(PlatformEvent.timestamp >= day7_ago, PlatformEvent.user_id != None)
            .scalar() or 0
        )

        # PostgreSQL: ->> json operator
        page_view_rows = db.session.execute(text("""
            SELECT extra_data->>'page' as page, COUNT(*) as cnt
            FROM platform_events
            WHERE event_type = 'PAGE_VIEW'
              AND timestamp >= :since
              AND extra_data->>'page' IS NOT NULL
            GROUP BY extra_data->>'page'
            ORDER BY cnt DESC
            LIMIT 10
        """), {'since': day7_ago.isoformat()}).fetchall()
        top_pages = [{'page': r[0], 'views': r[1]} for r in page_view_rows]

        college_rows = (
            db.session.query(College.name, func.count(PlatformEvent.id).label('cnt'))
            .join(PlatformEvent, PlatformEvent.college_id == College.id)
            .filter(PlatformEvent.timestamp >= day7_ago)
            .group_by(College.id, College.name)
            .order_by(func.count(PlatformEvent.id).desc())
            .limit(8).all()
        )
        top_colleges = [{'name': r[0], 'value': r[1]} for r in college_rows]

        return jsonify({
            'totalToday':    total_today,
            'total7d':       total_7d,
            'uniqueUsers7d': unique_users_7d,
            'eventsByType':  events_by_type,
            'eventsByDay':   events_by_day,
            'topPages':      top_pages,
            'topColleges':   top_colleges,
        }), 200
    except Exception as e:
        logger.error("telemetry_stats_error", error=str(e))
        return jsonify({
            'totalToday': 0, 'total7d': 0, 'uniqueUsers7d': 0,
            'eventsByType': [], 'eventsByDay': [], 'topPages': [], 'topColleges': [],
            'error': 'Internal Server Error'
        }), 500



# ─── POST /ask — AI natural-language query engine ───────────────────────────
@telemetry_bp.route('/ask', methods=['POST'])
@role_required('PLATFORM_ADMIN')
def ask_ai():
    """
    Convert a plain-English question into a safe PostgreSQL SELECT query using
    Google Gemini, execute it inside a read-only transaction, and return results.
    """
    from utils.rate_limit import check_rate_limit
    limit_resp = check_rate_limit("10/minute", scope="telemetry_ask")
    if limit_resp:
        return limit_resp
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        return jsonify({'error': 'AI not configured — set GEMINI_API_KEY in environment.'}), 503

    data = request.get_json(silent=True) or {}
    question = str(data.get('question', '')).strip()
    if not question:
        return jsonify({'error': 'No question provided.'}), 400

    # --- Build the AI prompt (PostgreSQL, allowlisted non-PII tables only) ---
    schema_info = """
Database: PostgreSQL — Event Hub platform (public analytics tables only)
Tables:
  colleges(id, name, location, status, is_verified, created_at)
    status values: PENDING, APPROVED, REJECTED, SUSPENDED
  clubs(id, name, category, status, college_id, created_at)
  events(id, title, category, venue, status, college_id, club_id, event_date,
         current_registrations, max_participants, registration_fee, created_at)
    status values: UPCOMING, ONGOING, COMPLETED, CANCELLED
  event_registrations(id, event_id, status, registered_at)
    status values: PENDING, VERIFIED, REJECTED
  team_registrations(id, event_id, team_name, status, created_at)
  platform_events(id, event_type, entity_type, entity_id, college_id, extra_data, timestamp)
    event_type examples: PAGE_VIEW, LOGIN, REGISTRATION, EVENT_VIEW, CLUB_VIEW, SEARCH, FEEDBACK_SUBMITTED
  feedback(id, rating, comment, created_at)
    rating: 1-5
"""
    system_prompt = (
        "You are a PostgreSQL expert. Convert the user's question into a single safe PostgreSQL SELECT query. "
        "RULES: (1) Return ONLY the SQL query — no explanation, no markdown, no backticks, no comments. "
        "(2) Only SELECT from the listed tables — never reference users, otps, emails, phones, passwords, or payment references. "
        "(3) Never use UNION, subqueries modifying data, or any mutating/admin SQL keyword. "
        "(4) Use TO_CHAR(column, 'YYYY-MM-DD') for date formatting. "
        "(5) Limit results to at most 100 rows. "
        f"\n\nSchema:\n{schema_info}"
    )

    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name='gemini-1.5-flash',
            system_instruction=system_prompt
        )
        response = model.generate_content(question, request_options={"timeout": 15})
        sql = response.text.strip()
        # Strip accidental markdown fences
        if sql.startswith('```'):
            sql = sql.split('```')[1]
            if sql.lower().startswith('sql'):
                sql = sql[3:]
            sql = sql.strip()
    except Exception as e:
        logger.error("telemetry_ask_ai_error", error=str(e))
        return jsonify({'error': 'AI query generation timed out or failed.'}), 504

    is_safe, safe_sql, reason = validate_readonly_select(sql)
    if not is_safe:
        logger.warning("telemetry_ask_blocked_sql", reason=reason)
        return jsonify({'error': f'Blocked unsafe query: {reason}'}), 400

    # Execute inside a read-only transaction with a statement timeout (Postgres)
    try:
        dialect = db.engine.dialect.name
        if dialect == 'postgresql':
            db.session.execute(text("SET LOCAL TRANSACTION READ ONLY"))
            db.session.execute(text("SET LOCAL statement_timeout = '5000ms'"))
        result = db.session.execute(text(safe_sql))
        rows = result.fetchmany(100)
        columns = list(result.keys())
        data_out = [dict(zip(columns, row)) for row in rows]
        db.session.rollback()
        return jsonify({
            'question': question,
            'sql':      sql,
            'columns':  columns,
            'results':  data_out,
            'rowCount': len(data_out),
        }), 200
    except Exception as e:
        db.session.rollback()
        logger.error("telemetry_ask_sql_error", error=str(e))
        return jsonify({'error': 'SQL execution failed.'}), 400
