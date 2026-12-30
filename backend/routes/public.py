from flask import Blueprint, jsonify, request, make_response
from models import College, Club, Event, User, EventRegistration, ClubRole
from datetime import date
from extensions import db
from sqlalchemy import or_, and_, func
from sqlalchemy.orm import joinedload
from utils.event_utils import update_event_status_logic
from utils.cache import response_cache
from utils.pagination import parse_pagination, apply_pagination_headers

public_bp = Blueprint('public', __name__)


def _serialize_colleges(colleges):
    """Batch-load counts for colleges to eliminate N+1 queries (4 queries total)."""
    if not colleges:
        return []
    ids = [c.id for c in colleges]
    club_counts = dict(
        db.session.query(Club.college_id, func.count(Club.id))
        .filter(Club.college_id.in_(ids)).group_by(Club.college_id).all()
    )
    event_counts = dict(
        db.session.query(Event.college_id, func.count(Event.id))
        .filter(Event.college_id.in_(ids)).group_by(Event.college_id).all()
    )
    upcoming_counts = dict(
        db.session.query(Event.college_id, func.count(Event.id))
        .filter(Event.college_id.in_(ids), Event.status == 'UPCOMING')
        .group_by(Event.college_id).all()
    )
    student_counts = dict(
        db.session.query(User.college_id, func.count(User.id))
        .filter(User.college_id.in_(ids), User.role == 'STUDENT', User.is_active == True)
        .group_by(User.college_id).all()
    )
    return [
        c.to_dict(counts={
            'clubs': club_counts.get(c.id, 0),
            'events': event_counts.get(c.id, 0),
            'upcoming': upcoming_counts.get(c.id, 0),
            'students': student_counts.get(c.id, 0),
        })
        for c in colleges
    ]


def _serialize_clubs(clubs):
    """Batch-load counts for clubs to eliminate N+1 queries."""
    if not clubs:
        return []
    ids = [c.id for c in clubs]
    member_counts = dict(
        db.session.query(ClubRole.club_id, func.count(ClubRole.id))
        .filter(ClubRole.club_id.in_(ids)).group_by(ClubRole.club_id).all()
    )
    event_counts = dict(
        db.session.query(Event.club_id, func.count(Event.id))
        .filter(Event.club_id.in_(ids)).group_by(Event.club_id).all()
    )
    reg_counts = dict(
        db.session.query(Event.club_id, func.count(EventRegistration.id))
        .join(Event, EventRegistration.event_id == Event.id)
        .filter(Event.club_id.in_(ids)).group_by(Event.club_id).all()
    )
    return [
        c.to_dict(counts={
            'members': member_counts.get(c.id, 0),
            'events': event_counts.get(c.id, 0),
            'registrations': reg_counts.get(c.id, 0),
        })
        for c in clubs
    ]


def _serialize_events(events):
    """Batch-load clubs, colleges, and registration counts to eliminate N+1 queries."""
    if not events:
        return []
    event_ids = [e.id for e in events]
    club_ids = list({e.club_id for e in events if e.club_id})
    college_ids = list({e.college_id for e in events if e.college_id})
    clubs_map = {c.id: c for c in Club.query.filter(Club.id.in_(club_ids)).all()} if club_ids else {}
    colleges_map = {c.id: c for c in College.query.filter(College.id.in_(college_ids)).all()} if college_ids else {}
    reg_counts = dict(
        db.session.query(EventRegistration.event_id, func.count(EventRegistration.id))
        .filter(EventRegistration.event_id.in_(event_ids), EventRegistration.status.in_(["PENDING", "VERIFIED"]))
        .group_by(EventRegistration.event_id).all()
    )
    return [
        e.to_dict(prefetched={
            'club': clubs_map.get(e.club_id),
            'college': colleges_map.get(e.college_id),
            'registration_count': reg_counts.get(e.id, 0),
        })
        for e in events
    ]

def get_viewer_college_id():
    try:
        from middleware.auth_middleware import verify_firebase_token, resolve_user
        decoded = verify_firebase_token()
        user = resolve_user(decoded)
        return user.college_id if user else None
    except:
        return None

@public_bp.route('/colleges', methods=['GET'])
def get_colleges():
    try:
        page, per_page = parse_pagination(default_per_page=20, max_per_page=100)
        q = (request.args.get('q') or '').strip()
        cache_key = None if q else f"public_colleges_p{page}_l{per_page}"

        if cache_key:
            cached = response_cache.get(cache_key)
            if cached is not None:
                resp = make_response(jsonify(cached["data"]), 200)
                return apply_pagination_headers(resp, cached["total"], page, per_page)

        base_query = College.query.filter(College.status.ilike('APPROVED'))
        if q:
            pattern = f"%{q}%"
            base_query = base_query.filter(or_(College.name.ilike(pattern), College.location.ilike(pattern)))
        total = base_query.count()
        colleges = base_query.order_by(College.id.asc()).offset((page - 1) * per_page).limit(per_page).all()
        data = _serialize_colleges(colleges)

        if cache_key:
            response_cache.set(cache_key, {"data": data, "total": total}, ttl_seconds=120)
        resp = make_response(jsonify(data), 200)
        return apply_pagination_headers(resp, total, page, per_page)
    except Exception as e:
        from utils.logging_utils import logger
        logger.error("public_colleges_error", error=str(e))
        return jsonify({
            'message': 'Internal Server Error'
        }), 500


@public_bp.route('/colleges/<int:college_id>', methods=['GET'])
def get_college(college_id):
    college = College.query.get_or_404(college_id)
    viewer_college_id = get_viewer_college_id()
    
    # Auto-update statuses on fetch
    raw_events = Event.query.filter(Event.college_id == college_id).all()
    for ev in raw_events:
        update_event_status_logic(ev)

    # Filter events based on status, scope and viewer's college
    all_events = Event.query.filter(
        Event.college_id == college_id,
        Event.status.in_(["UPCOMING", "ONGOING"])
    ).order_by(Event.event_date.asc()).all()
    
    all_past_events = Event.query.filter(
        Event.college_id == college_id,
        Event.status == "COMPLETED"
    ).order_by(Event.event_date.desc()).all()
    
    def filter_scope(events_list):
        filtered = []
        for e in events_list:
            if e.event_scope in ["INTER", None]:
                filtered.append(e.to_dict())
            elif e.event_scope == "INTRA" and e.college_id == viewer_college_id:
                filtered.append(e.to_dict())
        return filtered

    return jsonify({
        **college.to_dict(),
        "clubs": [c.to_dict() for c in college.clubs if c.status == 'APPROVED'],
        "events": filter_scope(all_events),
        "past_events": filter_scope(all_past_events)
    }), 200

@public_bp.route('/colleges/<int:college_id>/clubs', methods=['GET'])
def get_college_clubs(college_id):
    page, per_page = parse_pagination(default_per_page=20, max_per_page=100)
    base_query = Club.query.options(joinedload(Club.coordinator)).filter_by(college_id=college_id, status='APPROVED')
    total = base_query.count()
    clubs = base_query.order_by(Club.id.asc()).offset((page - 1) * per_page).limit(per_page).all()
    resp = make_response(jsonify(_serialize_clubs(clubs)), 200)
    return apply_pagination_headers(resp, total, page, per_page)

@public_bp.route('/clubs/<int:club_id>', methods=['GET'])
def get_club(club_id):
    from models import Registration
    club = Club.query.get_or_404(club_id)
    raw_events = Event.query.filter_by(club_id=club_id).all()
    for ev in raw_events:
        update_event_status_logic(ev)
    
    viewer_college_id = get_viewer_college_id()
    events = Event.query.filter(
        Event.club_id == club_id,
        Event.status.in_(["UPCOMING", "ONGOING"])
    ).order_by(Event.event_date.asc()).all()
    
    past_events = Event.query.filter(
        Event.club_id == club_id,
        Event.status == "COMPLETED"
    ).order_by(Event.event_date.desc()).all()

    def _visible_to_viewer(ev):
        if ev.event_scope in ("INTER", None):
            return True
        return viewer_college_id is not None and ev.college_id == viewer_college_id

    visible_events = [e for e in events if _visible_to_viewer(e)]
    visible_past_events = [e for e in past_events if _visible_to_viewer(e)]

    coordinator = User.query.get(club.coordinator_id)
    return jsonify({
        **club.to_dict(),
        'events': [e.to_dict() for e in visible_events],
        'past_events': [e.to_dict() for e in visible_past_events],
        'coordinatorName': coordinator.name if coordinator else None,
        'coordinatorEmail': coordinator.email if coordinator else None,
        'collegeName': club.college.name if club.college else None,
        'collegeId': club.college_id,
        'memberCount': Registration.query.join(Event).filter(Event.club_id==club_id).distinct(Registration.user_id).count(),
        'eventCount': len(visible_events)
    }), 200

@public_bp.route('/events', methods=['GET'])
def get_public_events():
    try:
        page, per_page = parse_pagination(default_per_page=20, max_per_page=100)
        q = (request.args.get('q') or '').strip()
        category = (request.args.get('category') or '').strip()
        cache_key = None if (q or category) else f"public_events_p{page}_l{per_page}"
        if cache_key:
            cached = response_cache.get(cache_key)
            if cached is not None:
                resp = make_response(jsonify(cached["data"]), 200)
                return apply_pagination_headers(resp, cached["total"], page, per_page)

        base_query = Event.query.filter(
            Event.status.in_(["UPCOMING", "ONGOING"]),
            or_(
                Event.event_scope == "INTER",
                Event.event_scope == None
            )
        )
        if category:
            base_query = base_query.filter(Event.category == category)
        if q:
            pattern = f"%{q}%"
            base_query = base_query.filter(
                or_(Event.title.ilike(pattern), Event.venue.ilike(pattern), Event.description.ilike(pattern))
            )
        total = base_query.count()
        events = base_query.order_by(Event.event_date.asc()).offset((page - 1) * per_page).limit(per_page).all()

        data = {"events": _serialize_events(events)}
        if cache_key:
            response_cache.set(cache_key, {"data": data, "total": total}, ttl_seconds=60)
        resp = make_response(jsonify(data), 200)
        return apply_pagination_headers(resp, total, page, per_page)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"message": "An internal server error occurred"}), 500

@public_bp.route('/events/<int:event_id>', methods=['GET'])
def get_event(event_id):
    event = Event.query.get_or_404(event_id)
    if event.event_scope == 'INTRA':
        viewer_college_id = get_viewer_college_id()
        if viewer_college_id is None or viewer_college_id != event.college_id:
            return jsonify({'error': 'Event not found'}), 404
    update_event_status_logic(event)
    return jsonify(event.to_dict()), 200

@public_bp.route('/flags', methods=['GET'])
def get_flags():
    """Return public boolean feature flags (all default to false)."""
    from utils.feature_flags import get_public_flags
    return jsonify(get_public_flags()), 200


@public_bp.route('/stats', methods=['GET'])
def get_stats():
    try:
        cached = response_cache.get("public_stats")
        if cached is not None:
            return jsonify(cached), 200

        total_colleges = College.query.filter_by(status='APPROVED').count()
        total_clubs = Club.query.filter_by(status='APPROVED').count()
        total_events = Event.query.filter_by(status='UPCOMING').count()
        total_students = User.query.filter_by(role='STUDENT').count()
        data = {
            'totalColleges': total_colleges,
            'totalClubs': total_clubs,
            'totalEvents': total_events,
            'totalStudents': total_students
        }
        response_cache.set("public_stats", data, ttl_seconds=120)  # 2-minute TTL
        return jsonify(data)
    except Exception as e:
        from utils.logging_utils import logger
        logger.error("public_stats_error", error=str(e))
        return jsonify({
            'message': 'Internal Server Error'
        }), 500


@public_bp.route('/search', methods=['GET'])
def search():
    q = request.args.get('q', '').strip()
    if not q or len(q) < 2:
        return jsonify({'colleges': [], 'events': [], 'clubs': []}), 200

    pattern = f'%{q}%'

    colleges = College.query.filter(
        College.status == 'APPROVED',
        College.name.ilike(pattern)
    ).limit(10).all()

    # Search should also only show INTER events for public as per prompt context
    events = Event.query.filter(
        Event.status.in_(['UPCOMING', 'ONGOING']),
        Event.event_scope == 'INTER',
        (Event.title.ilike(pattern) | Event.description.ilike(pattern) | Event.category.ilike(pattern))
    ).limit(10).all()

    clubs = Club.query.filter(
        Club.status == 'APPROVED',
        (Club.name.ilike(pattern) | Club.description.ilike(pattern) | Club.category.ilike(pattern))
    ).limit(10).all()

    return jsonify({
        'colleges': [c.to_dict() for c in colleges],
        'events': [e.to_dict() for e in events],
        'clubs': [c.to_dict() for c in clubs],
    }), 200
@public_bp.route("/clubs/<int:club_id>/stats",
                 methods=["GET"])
def get_club_stats_public(club_id):
    try:
        from models import ClubRole
        coords = ClubRole.query.filter_by(
            club_id=club_id,
            role="STUDENT_COORDINATOR"
        ).count()
        vols = ClubRole.query.filter_by(
            club_id=club_id,
            role="VOLUNTEER"
        ).count()
        return jsonify({
            "coordinators": coords,
            "volunteers":   vols
        }), 200
    except:
        return jsonify({"coordinators":0,"volunteers":0}),200

@public_bp.route("/clubs/<int:club_id>/coordinators", methods=["GET"])
def get_club_coordinators_public(club_id):
    try:
        from models import ClubCoordinator, ClubRole, User, Club
        club = Club.query.get(club_id)
        if not club:
            return jsonify([]), 404
            
        coordinators = []
        seen_user_ids = set()
        
        # 1. Staff Coordinators from ClubCoordinator table
        staff_coords = ClubCoordinator.query.filter_by(club_id=club_id).all()
        for sc in staff_coords:
            u = sc.user
            if u and u.id not in seen_user_ids:
                seen_user_ids.add(u.id)
                coordinators.append({
                    "name": u.name,
                    "email": u.email,
                    "role": "CLUB_COORDINATOR",
                    "isPrimary": sc.is_primary
                })
                
        # 2. Staff Coordinators from User table (Legacy/fallback support)
        legacy_staff = User.query.filter_by(role='CLUB_COORDINATOR', club_id=club_id).all()
        for u in legacy_staff:
            if u.id not in seen_user_ids:
                seen_user_ids.add(u.id)
                coordinators.append({
                    "name": u.name,
                    "email": u.email,
                    "role": "CLUB_COORDINATOR",
                    "isPrimary": (club.coordinator_id == u.id)
                })
                
        # 3. Student Coordinators from ClubRole table
        student_roles = ClubRole.query.filter_by(club_id=club_id, role="STUDENT_COORDINATOR").all()
        for sr in student_roles:
            u = sr.user
            if u and u.id not in seen_user_ids:
                seen_user_ids.add(u.id)
                coordinators.append({
                    "name": u.name,
                    "email": u.email,
                    "role": "STUDENT_COORDINATOR",
                    "isPrimary": False
                })
                
        # Sort so primary comes first, then other staff, then students
        def coord_sort_key(c):
            if c['isPrimary']: return 0
            if c['role'] == 'CLUB_COORDINATOR': return 1
            return 2
            
        coordinators.sort(key=coord_sort_key)
        
        return jsonify(coordinators), 200
        
    except Exception as e:
        print(f'COORDINATORS ERROR: {e}')
        return jsonify([]), 500

