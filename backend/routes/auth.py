from flask import Blueprint, request, jsonify, current_app
from middleware.auth_middleware import jwt_required, get_jwt_identity, firebase_token_required
import firebase_admin
from firebase_admin import auth as firebase_auth
from extensions import db
from models import User, College
from flask_limiter import Limiter
from utils.validators import validate_register_payload

auth_bp = Blueprint('auth', __name__)

# Hardcoded: only this email may be PLATFORM_ADMIN
PLATFORM_ADMIN_EMAIL = 'prathamkumarhr@gmail.com'


def _check_rate_limit(limit_string: str):
    """Enforce per-IP / per-user rate limit and return 429 with Retry-After."""
    from utils.rate_limit import check_rate_limit
    return check_rate_limit(limit_string)

@auth_bp.route('/google-login', methods=['POST'])
def google_login():
    # Rate limit: 20 login attempts per minute per IP (brute-force protection)
    limit_response = _check_rate_limit("20/minute")
    if limit_response:
        return limit_response
    try:
        data = request.get_json()
        id_token = data.get('idToken')
        if not id_token:
            return jsonify({'message': 'ID token required'}), 400

        # Verify the Firebase ID token with clock skew tolerance
        decoded_token = firebase_auth.verify_id_token(id_token, clock_skew_seconds=30)

        email = decoded_token.get('email')
        name = decoded_token.get('name', email.split('@')[0])
        photo = decoded_token.get('picture', None)

        if not email:
            return jsonify({'message': 'Email not found in token'}), 400

        user = User.query.filter_by(email=email).first()

        if not user:
            return jsonify({'error': 'Account not found. Please register first.'}), 404
        else:
            # Ensure firebase_uid is set if they previously registered differently
            if not user.firebase_uid:
                user.firebase_uid = decoded_token['uid']
                db.session.commit()

        if not user.is_active:
            return jsonify({'message': 'Account has been deactivated'}), 403

        if user.role in ('COLLEGE_ADMIN', 'CLUB_COORDINATOR'):
            college = user.college or (user.club.college if user.club else None)
            if college and college.status != 'APPROVED':
                return jsonify({
                    'blocked': True,
                    'reason': college.status,
                    'message': f'College {college.status.lower()}.'
                }), 403

        # We don't generate our own JWTs anymore, just return user JSON
        # The frontend will use Firebase auth token header automatically
        is_new_user = (user.college_id is None)

        return jsonify({
            'message': 'Login successful',
            'user': user.to_dict(),
            'isNewUser': is_new_user
        }), 200

    except firebase_auth.InvalidIdTokenError:
        return jsonify({'message': 'Invalid Google token'}), 401
    except Exception as e:
        db.session.rollback()
        print(f'Google login error: {e}')
        return jsonify({'message': "An internal server error occurred"}), 500


@auth_bp.route('/login', methods=['POST'])
@jwt_required()
def login():
    # Rate limit: 20 login attempts per minute per IP (brute-force protection)
    limit_response = _check_rate_limit("20/minute")
    if limit_response:
        return limit_response
    # Since Firebase handles actual authentication, the frontend just calls /login
    # with the Firebase token in the header. Our jwt_required middleware will 
    # verify it and set request.user. We just need to return the user details.
    user = request.user

    if not user.is_active:
        return jsonify({'message': 'Your account has been deactivated.'}), 403

    if user.role in ('COLLEGE_ADMIN', 'CLUB_COORDINATOR'):
        college = user.college or (user.club.college if user.club else None)
        if college and college.status != 'APPROVED':
            return jsonify({
                'blocked': True,
                'reason': college.status,
                'message': f'College {college.status.lower()}.'
            }), 403

    return jsonify({
        'user': user.to_dict()
    }), 200

@auth_bp.route('/register', methods=['POST'])
@firebase_token_required()
def register():
    # Rate limit: 5 registrations per minute per IP (anti-spam account creation)
    limit_response = _check_rate_limit("5/minute")
    if limit_response:
        return limit_response
    data = request.get_json(silent=True)
    cleaned, err = validate_register_payload(data)
    if err:
        return jsonify({'error': err}), 400

    name = cleaned['name']
    college_id = cleaned['collegeId']
    college_name_manual = cleaned['collegeNameManual']

    decoded_token = request.decoded_token
    email = decoded_token.get('email', '').strip().lower()
    firebase_uid = decoded_token['uid']

    if not email:
        return jsonify({'error': 'Valid Firebase email required'}), 400

    # Prevent anyone from self-registering as or over the platform admin account
    if email == PLATFORM_ADMIN_EMAIL:
        return jsonify({'error': 'This email is reserved for the platform administrator.'}), 403

    if User.query.filter_by(firebase_uid=firebase_uid).first() or User.query.filter_by(email=email).first():
        return jsonify({'error': 'Account already registered in database'}), 409

    if college_id:
        college = College.query.filter_by(id=college_id, status='APPROVED').first()
        if not college:
            return jsonify({'error': 'Selected college is not available or approved'}), 400

    roll_number = cleaned['rollNumber']
    department = cleaned['department']
    year_of_study = cleaned['yearOfStudy']
    semester = cleaned['semester']
    phone = cleaned['phone']

    user = User(
        name=name,
        email=email,
        password_hash='FIREBASE_AUTH',
        firebase_uid=firebase_uid,
        role='STUDENT',
        college_id=college_id,
        college_name_manual=college_name_manual,
        roll_number=roll_number,
        department=department,
        year_of_study=year_of_study,
        semester=semester,
        phone=phone,
        is_active=True
    )
    db.session.add(user)
    db.session.commit()

    return jsonify({
        'message': 'Registration successful 🎉', 
        'user': user.to_dict(),
        'token': decoded_token # Not used by our backend but expected by the user's prompt logic
    }), 201

@auth_bp.route('/register-college', methods=['POST'])
@firebase_token_required()
def register_college():
    # Rate limit: 5 college registrations per minute per IP (anti-spam)
    limit_response = _check_rate_limit("5/minute")
    if limit_response:
        return limit_response
    data = request.get_json()

    # ── Required fields ─────────────────────────────────────────────────────
    college_name = data.get('collegeName', '').strip()
    location = data.get('location', '').strip()
    state = data.get('state', '').strip() or None
    affiliation = data.get('affiliation', '').strip() or None

    if not college_name or not location or not affiliation:
        return jsonify({'error': 'College name, city, and university affiliation are required'}), 400

    # ── Optional college details ─────────────────────────────────────────────
    website = data.get('website', '').strip() or None
    description = data.get('description', '').strip() or None
    type_val = data.get('type', '').strip() or None
    contact_email = data.get('contactEmail', '').strip() or None
    naac_grade = data.get('naacGrade', '').strip() or None
    pin_code = data.get('pinCode', '').strip() or None
    phone = data.get('phone', '').strip() or None
    instagram = data.get('instagram', '').strip() or None
    facebook = data.get('facebook', '').strip() or None
    linkedin = data.get('linkedin', '').strip() or None
    ugc_recognized = data.get('ugcRecognized', '').strip() or None
    aiu_member = data.get('aiuMember', '').strip() or None
    autonomous_status = data.get('autonomousStatus', '').strip() or None
    total_students = data.get('totalStudents', '').strip() or None

    established_year = data.get('establishedYear')
    if established_year:
        try:
            established_year = int(established_year)
        except ValueError:
            established_year = None

    # ── Admin details ────────────────────────────────────────────────────────
    admin_name = data.get('adminName', '').strip()
    admin_designation = data.get('adminDesignation', '').strip() or None
    admin_phone = data.get('adminPhone', '').strip() or None

    decoded_token = request.decoded_token
    admin_email = decoded_token.get('email', '').strip().lower()
    firebase_uid = decoded_token['uid']

    if not admin_name or not admin_email:
        return jsonify({'error': 'Admin name and email are required'}), 400

    # Prevent platform admin email from being used as a college admin
    if admin_email == PLATFORM_ADMIN_EMAIL:
        return jsonify({'error': 'This email is reserved for the platform administrator.'}), 403

    if User.query.filter_by(firebase_uid=firebase_uid).first() or User.query.filter_by(email=admin_email).first():
        return jsonify({'error': 'Email already registered in database'}), 409

    if College.query.filter(College.name.ilike(college_name)).first():
        return jsonify({'error': 'A college with this name is already registered or pending'}), 409

    user = User(
        name=admin_name,
        email=admin_email,
        password_hash='FIREBASE_AUTH',
        firebase_uid=firebase_uid,
        role='COLLEGE_ADMIN',
        is_active=True
    )
    db.session.add(user)
    db.session.flush()

    college = College(
        name=college_name,
        location=location,
        state=state,
        pin_code=pin_code,
        website=website,
        description=description,
        type=type_val,
        affiliation=affiliation,
        established_year=established_year,
        contact_email=contact_email,
        phone=phone,
        naac_grade=naac_grade,
        instagram=instagram,
        facebook=facebook,
        linkedin=linkedin,
        ugc_recognized=ugc_recognized,
        aiu_member=aiu_member,
        autonomous_status=autonomous_status,
        total_students=total_students,
        admin_designation=admin_designation,
        admin_phone=admin_phone,
        status='PENDING',
        admin_id=user.id
    )
    db.session.add(college)
    db.session.flush()

    user.college_id = college.id
    db.session.commit()

    return jsonify({'message': 'College registration submitted for approval'}), 201

@auth_bp.route('/me', methods=['GET'])
@jwt_required(allow_blocked_college=True)
def me():
    # Return the real server-side college status so blocked CA/CC can browse public pages,
    # see their real status page without reload loops, and log out cleanly.
    user = request.user
    data = user.to_dict()
    if user.role in ('COLLEGE_ADMIN', 'CLUB_COORDINATOR'):
        college = user.college or (user.club.college if user.club else None)
        status = college.status if college else None
        data['collegeStatus'] = status
        data['collegeBlocked'] = bool(status and status != 'APPROVED')
    else:
        data['collegeStatus'] = user.college.status if user.college else None
        data['collegeBlocked'] = False
    return jsonify(data), 200


@auth_bp.route('/detect-college', methods=['GET'])
def detect_college():
    """
    Given ?email=student@eitfaridabad.co.in, tries to find a matching
    approved college in the DB by comparing the email domain against
    known college email patterns.
    Returns { collegeId, collegeName } or {} if no match.
    """
    email = request.args.get('email', '').strip().lower()
    if not email or '@' not in email:
        return jsonify({}), 200

    domain = email.split('@')[1]  # e.g. "eitfaridabad.co.in"

    # Free email providers — no college detection
    free_domains = {
        'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com',
        'live.com', 'icloud.com', 'me.com', 'protonmail.com',
        'ymail.com', 'rediffmail.com', 'aol.com'
    }
    if domain in free_domains:
        return jsonify({}), 200

    # Strip prefix parts of domain to get broader match
    # e.g. "eitfaridabad.co.in" → try "eitfaridabad"
    domain_parts = domain.replace('.co.in', '').replace('.ac.in', '') \
                         .replace('.edu.in', '').replace('.edu', '') \
                         .replace('.org', '').replace('.net', '')

    # Search approved colleges whose name contains domain keywords
    colleges = College.query.filter_by(status='APPROVED').all()

    def score(college):
        name_lower = college.name.lower()
        # Direct domain keyword match
        for part in domain_parts.split('.'):
            if len(part) > 3 and part in name_lower:
                return 2
        # Contact email domain match
        if college.contact_email and '@' in college.contact_email:
            if college.contact_email.split('@')[1].lower() == domain:
                return 3
        return 0

    best = max(colleges, key=score, default=None)
    if best and score(best) > 0:
        return jsonify({
            'collegeId': best.id,
            'collegeName': best.name,
            'confidence': score(best)
        }), 200

    return jsonify({}), 200
