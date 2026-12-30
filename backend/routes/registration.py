from flask import Blueprint, jsonify, request
from middleware.auth_middleware import jwt_required, get_jwt_identity, role_required
from models import Event, EventRegistration, User
from utils.logging_utils import log_activity, logger
from utils.file_upload import save_upload as save_file
from utils.validators import validate_payment_ref, validate_event_registration_payload
from extensions import db
from sqlalchemy.exc import IntegrityError
from datetime import datetime, date
import json

registration_bp = Blueprint('registration', __name__)

@registration_bp.route("/student/events/<int:event_id>/register", methods=["POST"])
@jwt_required()
def register_for_event(event_id):
    try:
        # 1. Identity Check
        user = getattr(request, 'user', None)
        if not user:
            return jsonify({"message": "User not authenticated"}), 401
        student_id = user.id
        
        # 2. Event Check
        event = Event.query.get(event_id)
        if not event:
            return jsonify({"message": "Event not found"}), 404

        if getattr(event, 'event_scope', 'INTRA') == 'INTRA' and user.college_id != event.college_id:
            return jsonify({"message": "This event is only open to students of the host college"}), 403

        from utils.event_utils import update_event_status_logic
        update_event_status_logic(event)

        # 3. Status/Deadline Checks
        if event.status != "UPCOMING":
            return jsonify({"message": f"Registration is closed. Event is {event.status.lower()}"}), 400

        if getattr(event, 'registration_deadline', None):
            if date.today() > event.registration_deadline:
                return jsonify({"message": "Registration deadline passed"}), 400

        # 4. Limit Checks
        part_type = getattr(event, 'participation_type', getattr(event, 'registration_type', 'INDIVIDUAL'))
        if part_type == 'TEAM':
            if event.max_teams:
                team_count = EventRegistration.query.filter(
                    EventRegistration.event_id == event_id,
                    EventRegistration.status.in_(["PENDING", "VERIFIED"])
                ).count()
                if team_count >= event.max_teams:
                    return jsonify({"message": "Event has reached maximum team limit"}), 400
        else:
            if event.max_participants:
                count = EventRegistration.query.filter(
                    EventRegistration.event_id == event_id,
                    EventRegistration.status.in_(["PENDING", "VERIFIED"])
                ).count()
                if count >= event.max_participants:
                    return jsonify({"message": "Event is fully booked"}), 400

        # 5. Duplicate Check
        existing = EventRegistration.query.filter_by(
            event_id=event_id, student_id=student_id
        ).first()
        if existing:
            return jsonify({
                "message": "Already registered",
                "registration": existing.to_dict()
            }), 409

        # 6. Registration Logic
        body = request.get_json(silent=True) or {}
        if not isinstance(body, dict):
            return jsonify({"message": "Invalid JSON body"}), 400
        team_data, err = validate_event_registration_payload(
            body.get('teamName'), body.get('teamMembers')
        )
        if err:
            return jsonify({"message": err}), 400

        fee = getattr(event, 'registration_fee', 0) or 0
        if fee == 0:
            reg = EventRegistration(
                event_id=event_id,
                student_id=student_id,
                status="VERIFIED",  # Auto-confirmed for free events
                payment_amount=0,
                team_name=team_data['teamName'],
                team_members=team_data['teamMembers']
            )
            db.session.add(reg)
            
            log_activity(
                club_id=event.club_id,
                college_id=event.college_id,
                actor_id=student_id,
                action="NEW_REGISTRATION",
                details=f"{user.name} registered for '{event.title}' (Free)"
            )
            
            db.session.commit()
            return jsonify({
                "message": "Successfully registered!",
                "registration": reg.to_dict()
            }), 201

        # PAID event
        return jsonify({
            "message": "This is a paid event. Please complete payment.",
            "requiresPayment": True,
            "fee": fee,
            "upiId": getattr(event, 'upi_id', None)
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error("registration_error", error=str(e), event_id=event_id)
        return jsonify({
            "message": "Registration failed due to server error",
            "error": "An internal server error occurred"
        }), 500

@registration_bp.route("/student/events/<int:event_id>/submit-payment", methods=["POST"])
@jwt_required()
def submit_payment(event_id):
    identity = get_jwt_identity()
    student_id = identity.get("userId") or identity.get("id") if isinstance(identity, dict) else identity

    event = Event.query.get_or_404(event_id)

    user = request.user
    if getattr(event, 'event_scope', 'INTRA') == 'INTRA' and user.college_id != event.college_id:
        return jsonify({"message": "This event is only open to students of the host college"}), 403

    if event.registration_fee == 0:
        return jsonify({"message": "Free event — no payment needed"}), 400

    # Check not already registered
    existing = EventRegistration.query.filter_by(
        event_id=event_id, student_id=student_id
    ).first()
    if existing:
        return jsonify({
            "message": "Already submitted",
            "registration": existing.to_dict()
        }), 409

    payment_ref, err = validate_payment_ref(request.form.get('paymentRef'))
    if err:
        return jsonify({"message": err}), 400

    team_data, err = validate_event_registration_payload(
        request.form.get('teamName'), request.form.get('teamMembers')
    )
    if err:
        return jsonify({"message": err}), 400

    screenshot = request.files.get("screenshot")
    if not screenshot or not screenshot.filename:
        return jsonify({"message": "Payment screenshot is required"}), 400

    url = save_file(screenshot, "payment_screenshots", is_private=True)
    if not url:
        return jsonify({"message": "Invalid image file. Upload a JPG, PNG, GIF, or WEBP under 5MB."}), 400

    reg = EventRegistration(
        event_id=event_id,
        student_id=student_id,
        status="PENDING",  # Requires admin verification
        payment_screenshot_url=url,
        payment_amount=event.registration_fee,
        payment_ref=payment_ref,
        team_name=team_data['teamName'],
        team_members=team_data['teamMembers']
    )
    db.session.add(reg)

    log_activity(
        club_id=event.club_id,
        college_id=event.college_id,
        actor_id=student_id,
        action="NEW_REGISTRATION",
        details=f"{getattr(request, 'user', User.query.get(student_id)).name} submitted payment for '{event.title}'"
    )

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = EventRegistration.query.filter_by(
            event_id=event_id, student_id=student_id
        ).first()
        return jsonify({
            "message": "Already submitted",
            "registration": existing.to_dict() if existing else None
        }), 409

    return jsonify({
        "message": "Payment submitted and registration confirmed!",
        "registration": reg.to_dict()
    }), 201

@registration_bp.route("/my-registrations", methods=["GET"])
@jwt_required()
def get_my_registrations():
    user = request.user
    student_id = user.id

    registrations = EventRegistration.query.filter_by(
        student_id=student_id
    ).order_by(EventRegistration.registered_at.desc()).all()

    return jsonify({
        "registrations": [r.to_dict() for r in registrations]
    }), 200

# --- ADMIN RESET ROUTES ---

def _can_manage_event(user, event):
    if not user or not event:
        return False
    if user.role == "PLATFORM_ADMIN":
        return True
    if user.role == "COLLEGE_ADMIN":
        return user.college_id is not None and event.college_id == user.college_id
    if user.role == "CLUB_COORDINATOR":
        return user.club_id is not None and event.club_id == user.club_id
    return False


@registration_bp.route("/registrations/<int:reg_id>", methods=["DELETE"])
@role_required("CLUB_COORDINATOR", "COLLEGE_ADMIN", "PLATFORM_ADMIN")
def delete_registration(reg_id):
    user = request.user
    reg = EventRegistration.query.get_or_404(reg_id)

    if not _can_manage_event(user, reg.event):
        return jsonify({"message": "Unauthorized"}), 403

    db.session.delete(reg)
    db.session.commit()
    return jsonify({"message": "Registration deleted successfully"}), 200

@registration_bp.route("/events/<int:event_id>/reset-all", methods=["DELETE"])
@role_required("CLUB_COORDINATOR", "COLLEGE_ADMIN", "PLATFORM_ADMIN")
def reset_all_registrations(event_id):
    user = request.user
    event = Event.query.get_or_404(event_id)

    if not _can_manage_event(user, event):
        return jsonify({"message": "Unauthorized"}), 403

    EventRegistration.query.filter_by(event_id=event_id).delete()
    db.session.commit()
    return jsonify({"message": "All registrations reset successfully"}), 200
