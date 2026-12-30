from flask import Blueprint, request, jsonify
from middleware.auth_middleware import get_jwt_identity, role_required
from extensions import db, bcrypt
from models import User, College, Club, Event, Registration

platform_admin_bp = Blueprint('platform_admin', __name__)

# Only this email may hold the PLATFORM_ADMIN role — enforced system-wide
PLATFORM_ADMIN_EMAIL = 'prathamkumarhr@gmail.com'


@platform_admin_bp.route('/stats', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def get_stats():
    print(">>> TRACE: get_stats started")
    try:
        total_colleges = College.query.count()
        print(f">>> TRACE: total_colleges={total_colleges}")
        pending_colleges = College.query.filter_by(status='PENDING').count()
        print(f">>> TRACE: pending_colleges={pending_colleges}")
        total_clubs = Club.query.count()
        print(f">>> TRACE: total_clubs={total_clubs}")
        total_events = Event.query.count()
        print(f">>> TRACE: total_events={total_events}")
        
        # Exclude platform admins from user counts
        total_users = User.query.filter(User.role != 'PLATFORM_ADMIN').count()
        print(f">>> TRACE: total_users={total_users}")
        active_users = User.query.filter(User.role != 'PLATFORM_ADMIN', User.is_active == True).count()
        print(f">>> TRACE: active_users={active_users}")
        
        # Check if Registration exists and is correct name
        print(">>> TRACE: querying Registration count")
        total_registrations = Registration.query.count()
        print(f">>> TRACE: total_registrations={total_registrations}")
        
        # Data for frontend charts
        roles_distribution = [
            {'name': 'Students', 'value': User.query.filter_by(role='STUDENT').count()},
            {'name': 'College Admins', 'value': User.query.filter_by(role='COLLEGE_ADMIN').count()},
            {'name': 'Club Coordinators', 'value': User.query.filter_by(role='CLUB_COORDINATOR').count()}
        ]
        
        events_distribution = [
            {'name': 'Upcoming', 'value': Event.query.filter_by(status='UPCOMING').count()},
            {'name': 'Ongoing', 'value': Event.query.filter_by(status='ONGOING').count()},
            {'name': 'Completed', 'value': Event.query.filter_by(status='COMPLETED').count()}
        ]

        print(">>> TRACE: get_stats SUCCESS")
        return jsonify({
            'totalColleges': total_colleges,
            'pendingColleges': pending_colleges,
            'totalClubs': total_clubs,
            'totalEvents': total_events,
            'totalUsers': total_users,
            'activeUsers': active_users,
            'totalRegistrations': total_registrations,
            'rolesDistribution': roles_distribution,
            'eventsDistribution': events_distribution
        }), 200
    except Exception as e:
        from utils.logging_utils import logger
        logger.error("platform_admin_stats_error", error=str(e))
        return jsonify({'error': 'Internal Server Error'}), 500


@platform_admin_bp.route('/colleges', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def get_colleges():
    print(">>> TRACE: get_colleges started")
    try:
        colleges = College.query.order_by(College.created_at.desc()).all()
        print(f">>> TRACE: colleges_count={len(colleges)}")
        result = []
        for c in colleges:
            print(f">>> TRACE: serializing college={c.name}")
            try:
                result.append(c.to_dict())
            except Exception as inner_e:
                print(f">>> TRACE: to_dict FAILED for college={c.name}: {str(inner_e)}")
                result.append({'id': c.id, 'name': c.name, 'status': c.status, 'error': str(inner_e)})
        
        print(">>> TRACE: get_colleges SUCCESS")
        return jsonify(result), 200
    except Exception as e:
        from utils.logging_utils import logger
        logger.error("platform_admin_colleges_error", error=str(e))
        return jsonify({'error': 'Internal Server Error'}), 500



@platform_admin_bp.route('/colleges', methods=['POST'])
@role_required('PLATFORM_ADMIN')
def create_college():
    data = request.get_json()
    college_name = data.get('collegeName', '').strip()
    location = data.get('location', '').strip()
    description = data.get('description', '')
    website = data.get('website', '')
    admin_name = data.get('adminName', '').strip()
    admin_email = data.get('adminEmail', '').strip().lower()
    admin_password = data.get('adminPassword', '')

    if not college_name or not admin_name or not admin_email or not admin_password:
        return jsonify({'error': 'College name, admin name, email, and password are required'}), 400

    if User.query.filter_by(email=admin_email).first():
        return jsonify({'error': 'Admin email already exists'}), 409

    hashed = bcrypt.generate_password_hash(admin_password).decode('utf-8')
    admin_user = User(
        name=admin_name,
        email=admin_email,
        password_hash=hashed,
        role='COLLEGE_ADMIN',
        is_active=True
    )
    db.session.add(admin_user)
    db.session.flush()

    college = College(
        name=college_name,
        location=location,
        description=description,
        website=website,
        affiliation=data.get('affiliation', '').strip() or None,
        type=data.get('type', '').strip() or None,
        established_year=int(data.get('establishedYear')) if data.get('establishedYear') else None,
        contact_email=data.get('contactEmail', '').strip() or None,
        phone=data.get('phone', '').strip() or None,
        naac_grade=data.get('naacGrade', '').strip() or None,
        instagram=data.get('instagram', '').strip() or None,
        linkedin=data.get('linkedin', '').strip() or None,
        twitter=data.get('twitter', '').strip() or None,
        facebook=data.get('facebook', '').strip() or None,
        admin_id=admin_user.id,
        status='APPROVED',
        is_verified=True
    )
    db.session.add(college)
    db.session.flush()

    admin_user.college_id = college.id
    db.session.commit()

    return jsonify({'message': 'College created', 'college': college.to_dict()}), 201

VALID_COLLEGE_STATUSES = {'PENDING', 'APPROVED', 'REJECTED', 'SUSPENDED'}


def apply_college_status(college, new_status):
    """
    Single source of truth for college status transitions used by Approve,
    Reject, Suspend, and God Mode college edit.

    We intentionally do NOT mutate user.is_active on suspend/reject/approve:
    - Access for COLLEGE_ADMIN and CLUB_COORDINATOR is enforced dynamically
      from college.status in auth_middleware.py.
    - User has no deactivation_reason column, so an existing is_active=False
      cannot be safely distinguished from a manual account ban. When approving,
      we report adminStillInactive=True instead of silently re-enabling.
    """
    if new_status not in VALID_COLLEGE_STATUSES:
        raise ValueError(f"Invalid college status. Must be one of: {', '.join(sorted(VALID_COLLEGE_STATUSES))}")

    college.status = new_status
    warning = None
    admin_still_inactive = False

    if new_status == 'APPROVED':
        college.is_verified = True
        # Link students who registered with this college name manually
        manual_students = User.query.filter(
            User.role == "STUDENT",
            User.college_id == None,
            User.college_name_manual.ilike(f"%{college.name}%")
        ).all()
        for student in manual_students:
            student.college_id = college.id
            student.college_name_manual = None

        if college.admin and not college.admin.is_active:
            admin_still_inactive = True
            warning = (
                "College approved, but its admin account is still marked inactive. "
                "Because the database cannot tell whether it was disabled by a past "
                "suspension or manually, please re-activate it in the Users tab if appropriate."
            )
    elif new_status in ('REJECTED', 'PENDING'):
        college.is_verified = False

    from utils.cache import response_cache
    response_cache.clear()

    return {
        'adminStillInactive': admin_still_inactive,
        'warning': warning,
    }


@platform_admin_bp.route('/colleges/<int:college_id>/approve', methods=['PUT'])
@role_required('PLATFORM_ADMIN')
def approve_college(college_id):
    college = College.query.get_or_404(college_id)
    meta = apply_college_status(college, 'APPROVED')
    db.session.commit()
    payload = {'message': 'College approved and students linked', 'college': college.to_dict()}
    if meta['adminStillInactive']:
        payload['adminStillInactive'] = True
        payload['warning'] = meta['warning']
    return jsonify(payload), 200

@platform_admin_bp.route('/colleges/<int:college_id>/reject', methods=['PUT'])
@role_required('PLATFORM_ADMIN')
def reject_college(college_id):
    college = College.query.get_or_404(college_id)
    apply_college_status(college, 'REJECTED')
    db.session.commit()
    return jsonify({'message': 'College rejected', 'college': college.to_dict()}), 200

@platform_admin_bp.route('/colleges/<int:college_id>/suspend', methods=['PUT'])
@role_required('PLATFORM_ADMIN')
def suspend_college(college_id):
    college = College.query.get_or_404(college_id)
    apply_college_status(college, 'SUSPENDED')
    db.session.commit()
    return jsonify({'message': 'College suspended', 'college': college.to_dict()}), 200


@platform_admin_bp.route('/colleges/<int:college_id>', methods=['PUT'])
@role_required('PLATFORM_ADMIN')
def update_college(college_id):
    college = College.query.get_or_404(college_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Invalid JSON body.'}), 400

    if 'name' in data:
        name = (data.get('name') or '').strip() if isinstance(data.get('name'), str) else ''
        if not name:
            return jsonify({'error': 'College name is required.'}), 400
        if len(name) > 300:
            return jsonify({'error': 'College name must be 300 characters or fewer.'}), 400
        college.name = name

    if 'location' in data:
        loc = data.get('location')
        if loc is not None and not isinstance(loc, str):
            return jsonify({'error': 'Location must be text.'}), 400
        loc = (loc or '').strip()
        if len(loc) > 300:
            return jsonify({'error': 'Location must be 300 characters or fewer.'}), 400
        college.location = loc or None

    if 'website' in data:
        website = data.get('website')
        if website is not None and not isinstance(website, str):
            return jsonify({'error': 'Website must be text.'}), 400
        website = (website or '').strip()
        if website and not website.startswith(('http://', 'https://')):
            return jsonify({'error': 'Website must start with http:// or https://.'}), 400
        if len(website) > 300:
            return jsonify({'error': 'Website must be 300 characters or fewer.'}), 400
        college.website = website or None

    if 'description' in data:
        desc = data.get('description')
        if desc is not None and not isinstance(desc, str):
            return jsonify({'error': 'Description must be text.'}), 400
        desc = desc or ''
        if len(desc) > 5000:
            return jsonify({'error': 'Description must be 5000 characters or fewer.'}), 400
        college.description = desc

    meta = {'adminStillInactive': False, 'warning': None}
    if 'status' in data and data.get('status') not in (None, ''):
        new_status = str(data.get('status')).strip().upper()
        try:
            meta = apply_college_status(college, new_status)
        except ValueError as e:
            return jsonify({'error': str(e)}), 400

    from utils.cache import response_cache
    response_cache.clear()
    db.session.commit()

    payload = {'message': 'College updated', 'college': college.to_dict()}
    if meta['adminStillInactive']:
        payload['adminStillInactive'] = True
        payload['warning'] = meta['warning']
    return jsonify(payload), 200


@platform_admin_bp.route('/clubs/<int:club_id>', methods=['PUT'])
@role_required('PLATFORM_ADMIN')
def update_club(club_id):
    club = Club.query.get_or_404(club_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Invalid JSON body.'}), 400

    if 'name' in data:
        name = (data.get('name') or '').strip() if isinstance(data.get('name'), str) else ''
        if not name:
            return jsonify({'error': 'Club name is required.'}), 400
        if len(name) > 200:
            return jsonify({'error': 'Club name must be 200 characters or fewer.'}), 400
        club.name = name

    if 'category' in data:
        cat = data.get('category')
        if cat is not None and not isinstance(cat, str):
            return jsonify({'error': 'Category must be text.'}), 400
        cat = (cat or '').strip()
        if len(cat) > 100:
            return jsonify({'error': 'Category must be 100 characters or fewer.'}), 400
        club.category = cat or club.category

    if 'description' in data:
        desc = data.get('description')
        if desc is not None and not isinstance(desc, str):
            return jsonify({'error': 'Description must be text.'}), 400
        desc = desc or ''
        if len(desc) > 5000:
            return jsonify({'error': 'Description must be 5000 characters or fewer.'}), 400
        club.description = desc

    if 'status' in data and data.get('status') not in (None, ''):
        new_status = str(data.get('status')).strip().upper()
        if new_status not in {'APPROVED', 'PENDING', 'SUSPENDED', 'REJECTED'}:
            return jsonify({'error': 'Invalid club status.'}), 400
        club.status = new_status

    from utils.cache import response_cache
    response_cache.clear()
    db.session.commit()
    return jsonify({'message': 'Club updated', 'club': club.to_dict()}), 200


@platform_admin_bp.route('/events/<int:event_id>', methods=['PUT'])
@role_required('PLATFORM_ADMIN')
def update_event(event_id):
    from datetime import date as _date
    event = Event.query.get_or_404(event_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Invalid JSON body.'}), 400

    if 'title' in data:
        title = (data.get('title') or '').strip() if isinstance(data.get('title'), str) else ''
        if not title:
            return jsonify({'error': 'Event title is required.'}), 400
        if len(title) > 300:
            return jsonify({'error': 'Event title must be 300 characters or fewer.'}), 400
        event.title = title

    if 'venue' in data:
        venue = data.get('venue')
        if venue is not None and not isinstance(venue, str):
            return jsonify({'error': 'Venue must be text.'}), 400
        venue = (venue or '').strip()
        if len(venue) > 300:
            return jsonify({'error': 'Venue must be 300 characters or fewer.'}), 400
        event.venue = venue or event.venue

    if 'description' in data:
        desc = data.get('description')
        if desc is not None and not isinstance(desc, str):
            return jsonify({'error': 'Description must be text.'}), 400
        desc = desc or ''
        if len(desc) > 10000:
            return jsonify({'error': 'Description must be 10000 characters or fewer.'}), 400
        event.description = desc

    if 'status' in data and data.get('status') not in (None, ''):
        new_status = str(data.get('status')).strip().upper()
        if new_status not in {'UPCOMING', 'ONGOING', 'COMPLETED', 'CANCELLED'}:
            return jsonify({'error': 'Invalid event status.'}), 400
        event.status = new_status

    if 'eventDate' in data and data.get('eventDate') not in (None, ''):
        raw_date = str(data.get('eventDate')).strip()[:10]
        try:
            event.event_date = _date.fromisoformat(raw_date)
        except ValueError:
            return jsonify({'error': 'Event date must be a valid YYYY-MM-DD date.'}), 400

    from utils.cache import response_cache
    response_cache.clear()
    db.session.commit()
    return jsonify({'message': 'Event updated', 'event': event.to_dict()}), 200

@platform_admin_bp.route('/pending-approvals', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def get_pending_approvals():
    pending_colleges = College.query.filter_by(status='PENDING').all()
    pending_clubs = Club.query.filter_by(status='PENDING').all()
    return jsonify({
        'pendingColleges': [c.to_dict() for c in pending_colleges],
        'pendingClubs': [c.to_dict() for c in pending_clubs],
    }), 200

@platform_admin_bp.route('/recent-activity', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def get_recent_activity():
    recent_colleges = College.query.filter(College.admin_id != None).order_by(College.created_at.desc()).limit(5).all()
    recent_events = Event.query.order_by(Event.created_at.desc()).limit(5).all()
    recent_users = User.query.filter_by(role='STUDENT').order_by(User.created_at.desc()).limit(5).all()

    activity = []
    for c in recent_colleges:
        activity.append({
            'type': 'college_created',
            'message': f'College "{c.name}" was added',
            'time': c.created_at.isoformat() if c.created_at else None,
        })
    for e in recent_events:
        activity.append({
            'type': 'event_created',
            'message': f'Event "{e.title}" was created',
            'time': e.created_at.isoformat() if e.created_at else None,
        })
    for u in recent_users:
        activity.append({
            'type': 'student_registered',
            'message': f'Student "{u.name}" registered',
            'time': u.created_at.isoformat() if u.created_at else None,
        })

    activity.sort(key=lambda x: x['time'] or '', reverse=True)
    return jsonify(activity[:20]), 200

@platform_admin_bp.route('/users', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def get_users():
    """
    Returns ALL users: DB users merged with Firebase-only users.
    Firebase-only users (logged in but never completed registration) are
    included with source='firebase_only' and flagged accordingly.
    Also flags users missing college (except PLATFORM_ADMIN).
    """
    from firebase_admin import auth as firebase_auth

    # ── 1. Get all DB users (excluding platform admin) ──────────────────
    db_users = User.query.filter(User.role != 'PLATFORM_ADMIN').order_by(User.created_at.desc()).all()
    # Use strip().lower() on both sides to handle any whitespace/case differences
    db_by_email = {(u.email or '').strip().lower(): u for u in db_users}
    db_by_uid   = {u.firebase_uid: u for u in db_users if u.firebase_uid}

    result = []

    # ── 2. Add all DB users with extra flags ────────────────────────────
    for u in db_users:
        d = u.to_dict()
        d['source'] = 'database'
        # Enrich college name: use college_name_manual as fallback if college_id not linked
        if not d.get('collegeName') and u.college_name_manual:
            d['collegeName'] = u.college_name_manual + ' (unverified)'
        d['missingCollege'] = (
            u.college_id is None
            and not u.college_name_manual
            and u.role not in ('PLATFORM_ADMIN',)
        )
        result.append(d)

    # ── 3. Pull Firebase users and find orphans (not in DB) ─────────────
    try:
        page = firebase_auth.list_users()
        while page:
            for fb_user in page.users:
                email = (fb_user.email or '').strip().lower()
                uid   = fb_user.uid

                # Skip platform admin
                if email == PLATFORM_ADMIN_EMAIL.lower():
                    continue

                # Already in DB? Skip (already added above)
                if email in db_by_email or uid in db_by_uid:
                    continue

                # Firebase-only user — never completed registration
                result.append({
                    'id': None,
                    'firebaseUid': uid,
                    'name': fb_user.display_name or '(No name)',
                    'email': email,
                    'role': 'UNREGISTERED',
                    'collegeId': None,
                    'collegeName': None,
                    'isActive': not fb_user.disabled,
                    'createdAt': fb_user.user_metadata.creation_timestamp
                               and __import__('datetime').datetime.utcfromtimestamp(
                                   fb_user.user_metadata.creation_timestamp / 1000
                               ).isoformat(),
                    'source': 'firebase_only',
                    'missingCollege': True,
                    'profilePic': fb_user.photo_url,
                })

            page = page.get_next_page()

    except Exception as e:
        print(f'[platform_admin/users] Firebase list error: {e}')
        pass

    # Sort: DB users first (newest first), then Firebase-only (newest first)
    result.sort(key=lambda x: (0 if x['source'] == 'database' else 1, x.get('createdAt') or ''), reverse=False)

    return jsonify(result), 200


@platform_admin_bp.route('/users/<int:user_id>', methods=['DELETE'])
@role_required('PLATFORM_ADMIN')

def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.role == 'PLATFORM_ADMIN':
        return jsonify({'error': 'Cannot delete platform admin'}), 403
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': 'User deleted'}), 200


@platform_admin_bp.route('/users/firebase/<string:firebase_uid>', methods=['DELETE'])
@role_required('PLATFORM_ADMIN')
def delete_firebase_only_user(firebase_uid):
    """Delete a Firebase-only user (not in DB) from Firebase Auth."""
    from firebase_admin import auth as firebase_auth
    try:
        firebase_auth.delete_user(firebase_uid)
        return jsonify({'message': 'Firebase user deleted'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@platform_admin_bp.route('/users/<int:user_id>/toggle-active', methods=['PUT'])
@role_required('PLATFORM_ADMIN')
def toggle_user_active(user_id):
    user = User.query.get_or_404(user_id)
    if user.role == 'PLATFORM_ADMIN':
        return jsonify({'error': 'Cannot deactivate platform admin'}), 403
    user.is_active = not user.is_active
    db.session.commit()
    return jsonify({'message': 'User updated', 'is_active': user.is_active}), 200


@platform_admin_bp.route('/all-clubs', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def get_all_clubs():
    clubs = Club.query.order_by(Club.created_at.desc()).all()
    result = []
    for club in clubs:
        d = club.to_dict()
        d['collegeName'] = club.college.name if club.college else None
        result.append(d)
    return jsonify(result), 200


@platform_admin_bp.route('/all-events', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def get_all_events():
    events = Event.query.order_by(Event.created_at.desc()).all()
    result = []
    for e in events:
        d = e.to_dict()
        d['collegeName'] = e.college.name if e.college else None
        d['clubName'] = e.club.name if e.club else None
        result.append(d)
    return jsonify(result), 200


@platform_admin_bp.route('/all-registrations', methods=['GET'])
@role_required('PLATFORM_ADMIN')
def get_all_registrations():
    total = Registration.query.count()
    confirmed = Registration.query.filter_by(status='CONFIRMED').count()
    recent = Registration.query.order_by(Registration.registered_at.desc()).limit(50).all()
    result = []
    for r in recent:
        result.append({
            'id': r.id,
            'studentName': r.user.name if r.user else 'Unknown',
            'studentEmail': r.user.email if r.user else None,
            'eventTitle': r.event.title if r.event else 'Unknown',
            'collegeName': r.event.college.name if r.event and r.event.college else None,
            'registeredAt': r.registered_at.isoformat() if r.registered_at else None,
            'status': r.status,
        })
    return jsonify({'total': total, 'confirmed': confirmed, 'recent': result}), 200


@platform_admin_bp.route('/nuke-test-data', methods=['POST'])
@role_required('PLATFORM_ADMIN')
def nuke_test_data():
    """
    DESTRUCTIVE: Disabled outside explicit local development/testing.
    Requires BOTH FLASK_ENV in ('development', 'testing') AND ALLOW_NUKE_TEST_DATA=true.
    """
    import os
    env = (os.environ.get('FLASK_ENV') or 'production').lower()
    if env not in ('development', 'testing') or os.environ.get('ALLOW_NUKE_TEST_DATA') != 'true':
        return jsonify({'error': 'This endpoint is disabled in this environment.'}), 403

    data = request.get_json(silent=True) or {}
    if data.get('confirm') != 'NUKE_ALL_DATA':
        return jsonify({'error': 'Confirmation key required. Send { "confirm": "NUKE_ALL_DATA" }'}), 400

    try:
        from models import (
            TeamMember, TeamRegistration, EventRegistration, Registration,
            Notification, ClubRole, ClubCoordinator, ClubMembership,
            BroadcastMessage, ActivityLog, Feedback, PlatformEvent,
            Event, Club, College, OTP
        )

        # Delete in dependency order (children before parents)
        TeamMember.query.delete()
        TeamRegistration.query.delete()
        EventRegistration.query.delete()
        Registration.query.delete()
        Notification.query.delete()
        ClubRole.query.delete()
        ClubCoordinator.query.delete()
        ClubMembership.query.delete()
        BroadcastMessage.query.delete()
        ActivityLog.query.delete()
        Feedback.query.delete()
        PlatformEvent.query.delete()
        OTP.query.delete()
        Event.query.delete()
        Club.query.delete()

        # Delete all colleges and non-admin users
        College.query.delete()
        
        # Keep only the designated Platform Admin
        admin_emails = [PLATFORM_ADMIN_EMAIL]
        User.query.filter(~User.email.in_(admin_emails)).delete(synchronize_session='fetch')


        db.session.commit()

        return jsonify({'message': 'All test data wiped. Only Platform Admin remains.'}), 200

    except Exception as e:
        db.session.rollback()
        from utils.logging_utils import logger
        logger.error("nuke_test_data_error", error=str(e))
        return jsonify({'error': 'Internal Server Error'}), 500
