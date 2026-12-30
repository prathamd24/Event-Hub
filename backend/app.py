from dotenv import load_dotenv
load_dotenv()  # Must be first — loads .env before config.py reads os.environ

from flask import Flask, send_from_directory, jsonify, request
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import os

from extensions import db, bcrypt
from utils.logging_utils import logger, log_request_start, log_request_end, log_unhandled_exception

# ── Rate Limiter (shared across blueprints) ─────────────────────────────────
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],          # no global limit; we add per-route limits
    storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"),
)


def run_migrations(app):
    with app.app_context():
        db.create_all()
        try:
            from sqlalchemy import text
            db.session.execute(text("""
                ALTER TABLE event_registrations
                ADD CONSTRAINT IF NOT EXISTS unique_event_student
                UNIQUE (event_id, student_id);
            """))
            db.session.commit()
        except Exception:
            db.session.rollback()

        try:
            from sqlalchemy import text
            with db.engine.connect() as conn:
                # Table: events
                for column, col_type in [
                    ('cover_url', 'VARCHAR(300)'),
                    ('end_date', 'DATE'),
                    ('themes', 'JSON'),
                    ('prizes', 'JSON'),
                    ('eligibility', 'TEXT'),
                    ('event_photos', 'JSON'),
                    ('topics', 'JSON'),
                    ('highlights', 'JSON'),
                    ('chief_guests', 'JSON'),
                    ('judges', 'JSON'),
                    ('event_scope', "VARCHAR(20) DEFAULT 'INTRA'"),
                    ('venue_map_link', 'VARCHAR(500)'),
                    ('payment_qr_url', 'VARCHAR(500)'),
                    ('upi_id', 'VARCHAR(200)'),
                    ('upi_name', 'VARCHAR(100)'),
                    ('payment_qr', 'VARCHAR(500)'),
                    ('organized_by', "VARCHAR(20) DEFAULT 'COLLEGE'"),
                    ('participation_type', "VARCHAR(20) DEFAULT 'INDIVIDUAL'"),
                    ('min_team_size', 'INTEGER DEFAULT 1'),
                    ('max_team_size', 'INTEGER DEFAULT 1'),
                    ('max_teams', 'INTEGER'),
                    ('registration_type', "VARCHAR(20) DEFAULT 'INDIVIDUAL'"),
                ]:
                    try:
                        conn.execute(text(
                            f'ALTER TABLE events ADD COLUMN IF NOT EXISTS {column} {col_type}'
                        ))
                    except Exception:
                        pass

                try:
                    conn.execute(text("UPDATE events SET registration_type = 'INDIVIDUAL' WHERE registration_type IS NULL"))
                    conn.commit()
                except Exception:
                    conn.rollback()

                # Table: clubs
                for column, col_type in [
                    ('cover_url', 'VARCHAR(300)'),
                    ('gallery', 'TEXT'),
                    ('logo_url', 'VARCHAR(500)'),
                    ('instagram', 'VARCHAR(200)'),
                    ('club_photos', 'JSON'),
                ]:
                    try:
                        conn.execute(text(
                            f'ALTER TABLE clubs ADD COLUMN IF NOT EXISTS {column} {col_type}'
                        ))
                        conn.commit()
                    except Exception:
                        conn.rollback()

                # Table: colleges
                for column, col_type in [
                    ('instagram', 'VARCHAR(200)'),
                    ('affiliation', 'VARCHAR(300)'),
                    ('affiliations', 'JSON'),
                    ('custom_categories', 'JSON'),
                    ('college_photos', 'JSON'),
                    ('contact_email', 'VARCHAR(200)'),
                    ('phone', 'VARCHAR(30)'),
                    ('twitter', 'VARCHAR(100)'),
                    ('linkedin', 'VARCHAR(300)'),
                    ('facebook', 'VARCHAR(300)'),
                    ('established_year', 'INTEGER'),
                    ('type', 'VARCHAR(100)'),
                    ('naac_grade', 'VARCHAR(10)'),
                    # ── Verification & Accreditation fields ──────────────────
                    ('state', 'VARCHAR(100)'),
                    ('pin_code', 'VARCHAR(10)'),
                    ('ugc_recognized', 'VARCHAR(30)'),
                    ('aiu_member', 'VARCHAR(10)'),
                    ('autonomous_status', 'VARCHAR(50)'),
                    ('total_students', 'VARCHAR(30)'),
                    ('admin_designation', 'VARCHAR(200)'),
                    ('admin_phone', 'VARCHAR(30)'),
                ]:
                    try:
                        conn.execute(text(
                            f'ALTER TABLE colleges ADD COLUMN IF NOT EXISTS {column} {col_type}'
                        ))
                        conn.commit()
                    except Exception:
                        conn.rollback()

                # Table: users
                for column, col_type in [
                    ('volunteer_points', 'INTEGER DEFAULT 0'),
                    ('volunteer_badges', 'JSON'),
                    ('college_name_manual', 'VARCHAR(200)'),
                    ('google_auth', 'BOOLEAN DEFAULT FALSE'),
                    ('roll_number', 'VARCHAR(100)'),
                    ('department', 'VARCHAR(150)'),
                    ('year_of_study', 'VARCHAR(50)'),
                    ('semester', 'VARCHAR(50)'),
                    ('phone', 'VARCHAR(30)'),
                ]:
                    try:
                        conn.execute(text(
                            f'ALTER TABLE users ADD COLUMN IF NOT EXISTS {column} {col_type}'
                        ))
                        conn.commit()
                    except Exception:
                        conn.rollback()

                # Table: event_registrations
                for column, col_type in [
                    ('team_name', 'VARCHAR(200)'),
                    ('team_members', 'JSON'),
                    ('payment_ref', 'VARCHAR(200)'),
                    ('rejection_reason', 'TEXT'),
                ]:
                    try:
                        conn.execute(text(
                            f'ALTER TABLE event_registrations ADD COLUMN IF NOT EXISTS {column} {col_type}'
                        ))
                        conn.commit()
                    except Exception:
                        conn.rollback()

                # Table: team_registrations
                for column, col_type in [
                    ('leader_payment_status', "VARCHAR(20) DEFAULT 'UNPAID'"),
                    ('leader_payment_ref', 'VARCHAR(200)'),
                    ('payment_screenshot', 'VARCHAR(500)'),
                    ('leader_payment_screenshot', 'VARCHAR(500)'),
                ]:
                    try:
                        conn.execute(text(
                            f'ALTER TABLE team_registrations ADD COLUMN IF NOT EXISTS {column} {col_type}'
                        ))
                        conn.commit()
                    except Exception:
                        conn.rollback()

                for column, col_type in [
                    ('payment_status', "VARCHAR(20) DEFAULT 'UNPAID'"),
                    ('payment_ref', 'VARCHAR(200)'),
                    ('payment_screenshot', 'VARCHAR(500)'),
                    ('paid_at', 'TIMESTAMP'),
                ]:
                    try:
                        conn.execute(text(
                            f'ALTER TABLE team_members ADD COLUMN IF NOT EXISTS {column} {col_type}'
                        ))
                        conn.commit()
                    except Exception:
                        conn.rollback()

                try:
                    db.session.execute(text("ALTER TABLE colleges ADD COLUMN IF NOT EXISTS affiliations JSON"))
                    db.session.execute(text("ALTER TABLE colleges ADD COLUMN IF NOT EXISTS college_photos JSON"))
                    db.session.execute(text("ALTER TABLE colleges ADD COLUMN IF NOT EXISTS custom_categories JSON"))
                    db.session.commit()
                except Exception:
                    db.session.rollback()

                # platform_events telemetry table
                # Note: SERIAL and TIMESTAMP are PostgreSQL syntax (not SQLite)
                try:
                    conn.execute(text("""
                        CREATE TABLE IF NOT EXISTS platform_events (
                            id SERIAL PRIMARY KEY,
                            event_type VARCHAR(100) NOT NULL,
                            entity_type VARCHAR(50),
                            entity_id INTEGER,
                            user_id INTEGER REFERENCES users(id),
                            college_id INTEGER REFERENCES colleges(id),
                            extra_data JSON,
                            ip_address VARCHAR(50),
                            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        )
                    """))
                    conn.execute(text('CREATE INDEX IF NOT EXISTS ix_platform_events_event_type ON platform_events (event_type)'))
                    conn.execute(text('CREATE INDEX IF NOT EXISTS ix_platform_events_timestamp ON platform_events (timestamp)'))
                    conn.commit()
                    print('[Migration] platform_events table ready')
                except Exception as e:
                    print(f'[Migration] platform_events: {e}')
                    conn.rollback()

                # notifications table
                try:
                    conn.execute(text('''
                        CREATE TABLE IF NOT EXISTS notifications (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id),
                            title VARCHAR(200) NOT NULL,
                            message TEXT NOT NULL,
                            type VARCHAR(50) DEFAULT 'INFO',
                            link VARCHAR(500),
                            is_read BOOLEAN DEFAULT FALSE,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        )
                    '''))
                    conn.execute(text('CREATE INDEX IF NOT EXISTS ix_notifications_user_id ON notifications (user_id)'))
                    conn.execute(text('CREATE INDEX IF NOT EXISTS ix_notifications_is_read ON notifications (is_read)'))
                    conn.commit()
                    print('[Migration] notifications table ready')
                except Exception as e:
                    print(f'[Migration] notifications: {e}')
                    conn.rollback()



                # ── Cleanup: fix users whose college_name_manual was set to their email ──
                try:
                    conn.execute(text("""
                        UPDATE users
                        SET college_name_manual = NULL
                        WHERE college_name_manual IS NOT NULL
                          AND college_name_manual LIKE '%@%'
                    """))
                    conn.commit()
                    print('[Cleanup] Fixed email-as-college_name_manual entries')
                except Exception as e:
                    print(f'[Cleanup] email-as-college fix: {e}')
                    conn.rollback()

                # ── Auto-link students whose college_name_manual matches a college name ──
                # Handles case-insensitive mismatches (e.g. "echelon institute..." vs
                # "Echelon Institute...") for students who registered before college
                # was on the platform.
                try:
                    result = conn.execute(text("""
                        UPDATE users u
                        SET college_id = c.id,
                            college_name_manual = NULL
                        FROM colleges c
                        WHERE u.college_id IS NULL
                          AND u.college_name_manual IS NOT NULL
                          AND LOWER(TRIM(u.college_name_manual)) = LOWER(TRIM(c.name))
                          AND c.status = 'APPROVED'
                          AND u.role = 'STUDENT'
                    """))
                    conn.commit()
                    print(f'[AutoLink] Linked {result.rowcount} student(s) to colleges via name match')
                except Exception as e:
                    print(f'[AutoLink] college name link error: {e}')
                    conn.rollback()

        except Exception as e:
            print(f'Migration script error: {e}')
        seed_platform_admin()


def auto_update_event_statuses(app=None):
    """
    Background task: auto-update event statuses based on current date.
    Runs via APScheduler every 5 minutes — NOT on every request.
    """
    from models import Event
    from datetime import date
    ctx = app.app_context() if app else None
    try:
        if ctx:
            ctx.push()
        today = date.today()

        expired = Event.query.filter(
            Event.status.in_(["UPCOMING", "ONGOING"])
        ).all()

        changed = False
        for event in expired:
            event_end = getattr(event, "end_date", None) or event.event_date
            if not event_end:
                continue
            if event_end < today:
                event.status = "COMPLETED"
                changed = True
            elif event.event_date and event.event_date == today and event.status == "UPCOMING":
                event.status = "ONGOING"
                changed = True

        if changed:
            db.session.commit()
            # Invalidate public events cache so next request gets fresh data
            from utils.cache import response_cache
            response_cache.invalidate_public_caches()
            print("[Scheduler] Event statuses updated")
    except Exception as e:
        db.session.rollback()
        print(f"[Scheduler] Auto status update error: {e}")
    finally:
        if ctx:
            ctx.pop()


def cleanup_expired_otps(app=None):
    """Hourly job: delete expired OTPs so the table doesn't grow unbounded."""
    from models import OTP
    from datetime import datetime
    ctx = app.app_context() if app else None
    try:
        if ctx:
            ctx.push()
        deleted = OTP.query.filter(OTP.expires_at < datetime.utcnow()).delete()
        db.session.commit()
        if deleted:
            print(f"[Scheduler] Cleaned up {deleted} expired OTPs")
    except Exception as e:
        db.session.rollback()
        print(f"[Scheduler] OTP cleanup error: {e}")
    finally:
        if ctx:
            ctx.pop()

def sync_firebase_users(app=None):
    """
    Background task: sync Firebase Auth state → DB every 5 minutes.
    - User deleted in Firebase  → delete from DB
    - User disabled in Firebase → set is_active = False in DB
    - User re-enabled in Firebase → set is_active = True in DB
    """
    ctx = app.app_context() if app else None
    try:
        if ctx:
            ctx.push()

        import firebase_admin
        from firebase_admin import auth as firebase_auth

        # Build a map of {email → firebase_user} from Firebase
        fb_map = {}  # email → {'disabled': bool}
        page = firebase_auth.list_users()
        while page:
            for fb_user in page.users:
                if fb_user.email:
                    fb_map[fb_user.email.lower()] = {
                        'uid': fb_user.uid,
                        'disabled': fb_user.disabled,
                    }
            page = page.get_next_page()

        # Get all non-platform-admin DB users that use Firebase auth
        firebase_db_users = User.query.filter(
            User.role != 'PLATFORM_ADMIN',
            User.password_hash == 'FIREBASE_AUTH'
        ).all()

        deleted_count  = 0
        disabled_count = 0
        enabled_count  = 0

        for user in firebase_db_users:
            email = (user.email or '').lower()
            fb    = fb_map.get(email)

            if fb is None:
                # User was deleted from Firebase — remove from DB too
                db.session.delete(user)
                deleted_count += 1
            elif fb['disabled'] and user.is_active:
                # Disabled in Firebase → deactivate in DB
                user.is_active = False
                disabled_count += 1
            elif not fb['disabled'] and not user.is_active:
                # Re-enabled in Firebase → activate in DB
                user.is_active = True
                enabled_count += 1

        if deleted_count or disabled_count or enabled_count:
            db.session.commit()
            print(
                f'[Firebase Sync] deleted={deleted_count} '
                f'deactivated={disabled_count} reactivated={enabled_count}'
            )
        else:
            print('[Firebase Sync] All users in sync ✓')

    except Exception as e:
        db.session.rollback()
        print(f'[Firebase Sync] Error: {e}')
    finally:
        if ctx:
            ctx.pop()


def start_scheduler(app):
    """Start APScheduler to run background jobs every 5 minutes."""
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler(daemon=True)
        scheduler.add_job(
            func=auto_update_event_statuses,
            kwargs={"app": app},
            trigger="interval",
            minutes=5,
            id="event_status_updater",
            replace_existing=True,
        )
        scheduler.add_job(
            func=cleanup_expired_otps,
            kwargs={"app": app},
            trigger="interval",
            hours=1,
            id="otp_cleanup",
            replace_existing=True,
        )
        scheduler.add_job(
            func=sync_firebase_users,
            kwargs={"app": app},
            trigger="interval",
            minutes=5,
            id="firebase_user_sync",
            replace_existing=True,
        )
        scheduler.start()
        print("[Scheduler] APScheduler started — event statuses + Firebase sync every 5 minutes")
        return scheduler
    except Exception as e:
        print(f"[Scheduler] Failed to start: {e}")
        return None


def create_app():
    from werkzeug.middleware.proxy_fix import ProxyFix
    app = Flask(__name__)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config.from_object('config.Config')

    db.init_app(app)
    bcrypt.init_app(app)
    limiter.init_app(app)

    # ── Structured request logging ──────────────────────────────────────────
    app.before_request(log_request_start)
    app.after_request(log_request_end)

    # ── Invalidate public caches automatically after successful writes ──────
    @app.after_request
    def _invalidate_public_cache_on_write(response):
        from flask import request as _req
        if (
            _req.method in ("POST", "PUT", "PATCH", "DELETE")
            and 200 <= response.status_code < 400
            and _req.path.startswith(("/api/platform-admin/", "/api/college-admin/", "/api/club/"))
            and not _req.path.startswith("/api/platform-admin/metrics")
        ):
            from utils.cache import response_cache
            response_cache.invalidate_public_caches()
        return response

    # ── Keep staging hidden from search engines ────────────────────────────
    @app.after_request
    def _staging_noindex(response):
        if os.environ.get("APP_ENV", "").strip().lower() == "staging":
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    # ── Never cache private/authenticated API responses on CDNs ───────────
    @app.after_request
    def _prevent_private_api_caching(response):
        from flask import request as _req
        private_prefixes = (
            "/api/auth/",
            "/api/student/",
            "/api/club/",
            "/api/college-admin/",
            "/api/platform-admin/",
            "/api/sc/",
            "/api/notifications",
            "/api/files/payment-proof/",
        )
        if (
            "Cache-Control" not in response.headers
            and (_req.headers.get("Authorization") or _req.path.startswith(private_prefixes))
        ):
            response.headers["Cache-Control"] = "private, no-store"
        return response

    # ── Gzip compression fallback (if host didn't compress JSON/text) ──────
    @app.after_request
    def _gzip_compress(response):
        import gzip as _gzip
        from flask import request as _req
        if (
            response.direct_passthrough
            or response.status_code < 200
            or response.status_code >= 300
            or "Content-Encoding" in response.headers
            or "gzip" not in _req.headers.get("Accept-Encoding", "").lower()
        ):
            return response
        ctype = response.content_type or ""
        if not any(t in ctype for t in ("application/json", "text/", "javascript", "xml")):
            return response
        body = response.get_data()
        if len(body) < 512:
            return response
        compressed = _gzip.compress(body, compresslevel=6)
        if len(compressed) >= len(body):
            return response
        response.set_data(compressed)
        response.headers["Content-Encoding"] = "gzip"
        response.headers["Content-Length"] = str(len(compressed))
        vary = response.headers.get("Vary", "")
        if "accept-encoding" not in vary.lower():
            response.headers["Vary"] = f"{vary}, Accept-Encoding".strip(", ")
        return response

    # ── CORS — restrict to known origins only ──────────────────────────────
    allowed_origins = [
        "https://event-hub-8fe51.web.app",
        "https://event-hub-8fe51.firebaseapp.com",
        "http://localhost:5173",
        "http://localhost:5174",
    ]
    CORS(
        app,
        resources={r"/*": {"origins": allowed_origins}},
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization", "X-Requested-With", "X-Request-ID"],
        expose_headers=["X-Total-Count", "X-Page", "X-Per-Page", "X-Total-Pages", "Retry-After", "X-Request-ID"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        max_age=600,
    )

    from routes.auth import auth_bp
    from routes.public import public_bp
    from routes.platform_admin import platform_admin_bp
    from routes.college_admin import college_admin_bp
    from routes.club_coordinator import club_coordinator_bp
    from routes.student import student_bp
    # routes.otp is kept for reference but disabled (Render Free blocks SMTP port 587; nothing calls /api/otp)
    from routes.notifications import notifications_bp
    from routes.registration import registration_bp
    from routes.team_registration import team_bp
    from routes.student_coordinator import sc_bp
    from routes.feedback import feedback_bp
    from routes.telemetry import telemetry_bp
    from middleware.auth_middleware import role_required

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(public_bp, url_prefix='/api/public')
    app.register_blueprint(platform_admin_bp, url_prefix='/api/platform-admin')
    app.register_blueprint(college_admin_bp, url_prefix='/api/college-admin')
    app.register_blueprint(club_coordinator_bp, url_prefix='/api/club')
    app.register_blueprint(student_bp, url_prefix='/api/student')
    # app.register_blueprint(otp_bp, url_prefix='/api/otp')  # disabled: SMTP port 587 blocked on Render Free
    app.register_blueprint(notifications_bp, url_prefix='/api')
    app.register_blueprint(registration_bp, url_prefix='/api')
    app.register_blueprint(team_bp, url_prefix='/api')
    app.register_blueprint(sc_bp, url_prefix='/api/sc')
    app.register_blueprint(feedback_bp, url_prefix='/api/feedback')
    app.register_blueprint(telemetry_bp, url_prefix='/api/telemetry')

    @app.route('/')
    def health_check():
        version = os.environ.get('APP_VERSION') or os.environ.get('RENDER_GIT_COMMIT', 'dev')[:12]
        return jsonify({"status": "ok", "message": "Event Hub API is running", "version": version}), 200

    @app.route('/health')
    def health_deep():
        """Readiness/health endpoint used by Render healthCheckPath."""
        from sqlalchemy import text
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({"status": "ok", "db": "ok"}), 200
        except Exception as e:
            db.session.rollback()
            logger.error("health_check_db_failed", error=str(e))
            return jsonify({"status": "degraded", "db": "error"}), 503

    @app.route('/api/platform-admin/metrics', methods=['GET'])
    @role_required('PLATFORM_ADMIN')
    def get_metrics():
        from utils.metrics import latency_tracker
        return jsonify(latency_tracker.snapshot()), 200

    @app.route('/uploads/<path:filename>')
    def uploaded_file(filename):
        from flask import request as _req
        # Payment screenshots are PRIVATE and must never be served publicly.
        first_segment = filename.replace('\\', '/').lstrip('/').split('/', 1)[0].lower()
        if first_segment in ('payment_screenshots', 'payments'):
            return jsonify({"error": "Payment screenshots are private. Use the authenticated endpoint."}), 403
        upload_root = os.path.join(app.root_path, app.config['UPLOAD_FOLDER'])
        accept = _req.headers.get('Accept', '')
        if (
            'image/webp' in accept
            and _req.args.get('original') != '1'
            and filename.lower().endswith(('.png', '.jpg', '.jpeg'))
        ):
            webp_rel = filename.rsplit('.', 1)[0] + '.webp'
            abs_root = os.path.abspath(upload_root)
            abs_webp = os.path.abspath(os.path.join(abs_root, webp_rel))
            if abs_webp.startswith(abs_root + os.sep) and os.path.isfile(abs_webp):
                resp = send_from_directory(upload_root, webp_rel)
                resp.headers['Vary'] = 'Accept'
                return resp
        return send_from_directory(upload_root, filename)

    @app.route('/api/files/payment-proof/<string:folder>/<string:filename>', methods=['GET'])
    def get_private_payment_proof(folder, filename):
        """Serve private payment screenshots only to authorized users."""
        from middleware.auth_middleware import verify_firebase_token, resolve_user
        from models import EventRegistration, TeamRegistration, TeamMember
        from werkzeug.utils import secure_filename
        from flask import redirect

        if folder not in ('payment_screenshots', 'payments'):
            return jsonify({"error": "Not found"}), 404
        safe_name = secure_filename(filename)
        if not safe_name or safe_name != filename:
            return jsonify({"error": "Invalid filename"}), 400

        try:
            decoded = verify_firebase_token()
            user = resolve_user(decoded)
        except Exception:
            return jsonify({"error": "Authentication required"}), 401
        if not user or not user.is_active:
            return jsonify({"error": "Authentication required"}), 401

        candidates = (
            f"/api/files/payment-proof/{folder}/{safe_name}",
            f"/uploads/{folder}/{safe_name}",
        )

        authorized = False
        storage_ref = None

        # Check individual event registration
        reg = EventRegistration.query.filter(
            EventRegistration.payment_screenshot_url.in_(candidates)
        ).first()
        if reg and reg.event:
            storage_ref = reg.payment_screenshot_url
            if (
                user.role == 'PLATFORM_ADMIN'
                or reg.student_id == user.id
                or (user.role == 'COLLEGE_ADMIN' and reg.event.college_id == user.college_id)
                or (user.role == 'CLUB_COORDINATOR' and reg.event.club_id == user.club_id)
            ):
                authorized = True

        # Check team leader screenshot
        if not storage_ref:
            team = TeamRegistration.query.filter(
                db.or_(
                    TeamRegistration.leader_payment_screenshot.in_(candidates),
                    TeamRegistration.payment_screenshot.in_(candidates),
                )
            ).first()
            if team and team.event:
                storage_ref = team.leader_payment_screenshot or team.payment_screenshot
                is_team_member = any(m.user_id == user.id for m in team.members)
                if (
                    user.role == 'PLATFORM_ADMIN'
                    or team.leader_id == user.id
                    or is_team_member
                    or (user.role == 'COLLEGE_ADMIN' and team.event.college_id == user.college_id)
                    or (user.role == 'CLUB_COORDINATOR' and team.event.club_id == user.club_id)
                ):
                    authorized = True

        # Check team member screenshot
        if not storage_ref:
            member = TeamMember.query.filter(
                TeamMember.payment_screenshot.in_(candidates)
            ).first()
            if member and member.team and member.team.event:
                team = member.team
                storage_ref = member.payment_screenshot
                if (
                    user.role == 'PLATFORM_ADMIN'
                    or member.user_id == user.id
                    or team.leader_id == user.id
                    or (user.role == 'COLLEGE_ADMIN' and team.event.college_id == user.college_id)
                    or (user.role == 'CLUB_COORDINATOR' and team.event.club_id == user.club_id)
                ):
                    authorized = True

        if not authorized:
            return jsonify({"error": "Forbidden"}), 403

        if storage_ref and storage_ref.startswith('private:'):
            from utils.cloudinary_upload import get_signed_private_url
            signed = get_signed_private_url(storage_ref, expires_seconds=300)
            if not signed:
                return jsonify({"error": "Could not sign file URL"}), 502
            resp = redirect(signed, code=302)
            resp.headers['Cache-Control'] = 'private, no-store'
            return resp

        upload_root = os.path.abspath(os.path.join(app.root_path, app.config['UPLOAD_FOLDER'], folder))
        abs_target = os.path.abspath(os.path.join(upload_root, safe_name))
        if not abs_target.startswith(upload_root + os.sep) or not os.path.isfile(abs_target):
            return jsonify({"error": "File not found"}), 404
        resp = send_from_directory(upload_root, safe_name)
        resp.headers['Cache-Control'] = 'private, no-store'
        return resp

    def _serve_payment_ref(storage_ref):
        """Serve either a private Cloudinary ref (signed redirect) or local private file."""
        from flask import redirect
        if not storage_ref:
            return jsonify({"error": "No payment proof attached"}), 404
        if storage_ref.startswith('private:'):
            from utils.cloudinary_upload import get_signed_private_url
            signed = get_signed_private_url(storage_ref, expires_seconds=300)
            if not signed:
                return jsonify({"error": "Could not sign file URL"}), 502
            resp = redirect(signed, code=302)
            resp.headers['Cache-Control'] = 'private, no-store'
            return resp
        if storage_ref.startswith('/api/files/payment-proof/'):
            parts = storage_ref.removeprefix('/api/files/payment-proof/').split('/', 1)
        elif storage_ref.startswith('/uploads/'):
            parts = storage_ref.removeprefix('/uploads/').split('/', 1)
        else:
            return jsonify({"error": "Invalid storage reference"}), 400
        if len(parts) != 2 or parts[0] not in ('payment_screenshots', 'payments'):
            return jsonify({"error": "Invalid storage path"}), 400
        folder, fname = parts
        upload_root = os.path.abspath(os.path.join(app.root_path, app.config['UPLOAD_FOLDER'], folder))
        abs_target = os.path.abspath(os.path.join(upload_root, fname))
        if not abs_target.startswith(upload_root + os.sep) or not os.path.isfile(abs_target):
            return jsonify({"error": "File not found"}), 404
        resp = send_from_directory(upload_root, fname)
        resp.headers['Cache-Control'] = 'private, no-store'
        return resp

    @app.route('/api/files/payment-proof/registration/<int:reg_id>', methods=['GET'])
    @role_required('STUDENT', 'CLUB_COORDINATOR', 'COLLEGE_ADMIN', 'PLATFORM_ADMIN')
    def get_registration_payment_proof(reg_id):
        from models import EventRegistration
        user = request.user
        reg = EventRegistration.query.get_or_404(reg_id)
        if not reg.event:
            return jsonify({"error": "Not found"}), 404
        allowed = (
            user.role == 'PLATFORM_ADMIN'
            or reg.student_id == user.id
            or (user.role == 'COLLEGE_ADMIN' and reg.event.college_id == user.college_id)
            or (user.role == 'CLUB_COORDINATOR' and reg.event.club_id == user.club_id)
        )
        if not allowed:
            return jsonify({"error": "Forbidden"}), 403
        return _serve_payment_ref(reg.payment_screenshot_url)

    @app.route('/api/files/payment-proof/team-leader/<int:team_id>', methods=['GET'])
    @role_required('STUDENT', 'CLUB_COORDINATOR', 'COLLEGE_ADMIN', 'PLATFORM_ADMIN')
    def get_team_leader_payment_proof(team_id):
        from models import TeamRegistration
        user = request.user
        team = TeamRegistration.query.get_or_404(team_id)
        if not team.event:
            return jsonify({"error": "Not found"}), 404
        is_member = any(m.user_id == user.id for m in team.members)
        allowed = (
            user.role == 'PLATFORM_ADMIN'
            or team.leader_id == user.id
            or is_member
            or (user.role == 'COLLEGE_ADMIN' and team.event.college_id == user.college_id)
            or (user.role == 'CLUB_COORDINATOR' and team.event.club_id == user.club_id)
        )
        if not allowed:
            return jsonify({"error": "Forbidden"}), 403
        return _serve_payment_ref(team.leader_payment_screenshot or team.payment_screenshot)

    @app.route('/api/files/payment-proof/team-member/<int:member_id>', methods=['GET'])
    @role_required('STUDENT', 'CLUB_COORDINATOR', 'COLLEGE_ADMIN', 'PLATFORM_ADMIN')
    def get_team_member_payment_proof(member_id):
        from models import TeamMember
        user = request.user
        member = TeamMember.query.get_or_404(member_id)
        team = member.team
        if not team or not team.event:
            return jsonify({"error": "Not found"}), 404
        allowed = (
            user.role == 'PLATFORM_ADMIN'
            or member.user_id == user.id
            or team.leader_id == user.id
            or (user.role == 'COLLEGE_ADMIN' and team.event.college_id == user.college_id)
            or (user.role == 'CLUB_COORDINATOR' and team.event.club_id == user.club_id)
        )
        if not allowed:
            return jsonify({"error": "Forbidden"}), 403
        return _serve_payment_ref(member.payment_screenshot)

    # Manual trigger (PLATFORM_ADMIN only)
    @app.route("/api/admin/sync-event-statuses", methods=["POST"])
    @role_required('PLATFORM_ADMIN')
    def sync_statuses():
        auto_update_event_statuses()
        return jsonify({"message": "Statuses synced"}), 200

    # ── NOTE: before_request hook REMOVED ──────────────────────────────────
    # auto_update_event_statuses() was previously called on EVERY request.
    # It is now handled by APScheduler every 5 minutes (see start_scheduler).

    if os.environ.get('RUN_MIGRATIONS') == 'true' or os.environ.get('FLASK_ENV') == 'development':
        run_migrations(app)
    else:
        with app.app_context():
            db.create_all()
            seed_platform_admin()

    # ── Start background scheduler ──────────────────────────────────────────
    from werkzeug.exceptions import HTTPException

    @app.errorhandler(HTTPException)
    def handle_http_exception(e):
        return jsonify({"error": e.description or e.name}), e.code

    @app.errorhandler(500)
    def handle_500(e):
        log_unhandled_exception(e)
        return jsonify({"error": "Internal Server Error"}), 500

    @app.errorhandler(Exception)
    def handle_exception(e):
        if isinstance(e, HTTPException):
            return jsonify({"error": e.description or e.name}), e.code
        log_unhandled_exception(e)
        return jsonify({"error": "An unexpected error occurred"}), 500

    return app



def create_notification(user_id, title, message, type_, link=None):
    from models import Notification
    try:
        notif = Notification(
            user_id=user_id, title=title,
            message=message, type=type_, link=link
        )
        db.session.add(notif)
        print(f"Notification created for user {user_id}: {title}")
    except Exception as e:
        print(f"Error creating notification: {e}")


def seed_platform_admin():
    from models import User, College
    PLATFORM_ADMIN_EMAIL = 'prathamkumarhr@gmail.com'

    # ── 1. Ensure the one true platform admin exists ───────────────────────
    admin = User.query.filter_by(email=PLATFORM_ADMIN_EMAIL).first()
    if not admin:
        admin = User(
            name='Pratham Kumar',
            email=PLATFORM_ADMIN_EMAIL,
            password_hash='FIREBASE_AUTH',
            role='PLATFORM_ADMIN',
            is_active=True,
            college_id=None
        )
        db.session.add(admin)
        print(f'[Seed] Platform Admin created: {PLATFORM_ADMIN_EMAIL}')
    else:
        if admin.role != 'PLATFORM_ADMIN' or admin.college_id is not None:
            admin.role = 'PLATFORM_ADMIN'
            admin.college_id = None
            print(f'[Seed] Platform Admin role fixed: {PLATFORM_ADMIN_EMAIL}')

    # ── 2. Demote any rogue PLATFORM_ADMINs ────────────────────────────────
    rogue = User.query.filter(
        User.role == 'PLATFORM_ADMIN',
        User.email != PLATFORM_ADMIN_EMAIL
    ).all()
    for u in rogue:
        u.role = 'STUDENT'
        print(f'[Seed] Demoted rogue PLATFORM_ADMIN → STUDENT: {u.email}')

    db.session.commit()




if __name__ == '__main__':
    app = create_app()
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', debug=True, port=port)
