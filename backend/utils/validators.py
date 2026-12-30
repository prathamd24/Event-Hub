"""
Lightweight, zero-dependency server-side input validators for registration
and payment endpoints.
"""
import json
import re

_PAYMENT_REF_RE = re.compile(r"^[A-Za-z0-9._:/-]{6,64}$")
_PHONE_ALLOWED_RE = re.compile(r"^[0-9+\-\s()]+$")


def validate_payment_ref(value):
    """Return (cleaned_ref, None) or (None, error_message)."""
    if not isinstance(value, str):
        return None, "Transaction Reference Number is required."
    cleaned = value.strip()
    if not cleaned:
        return None, "Transaction Reference Number is required."
    if not _PAYMENT_REF_RE.match(cleaned):
        return None, (
            "Transaction Reference Number must be 6 to 64 characters using "
            "only letters, numbers, spaces excluded, or . _ - / :"
        )
    return cleaned, None


def validate_event_registration_payload(team_name=None, team_members=None):
    """Validate optional teamName and teamMembers (list or JSON string)."""
    cleaned_name = None
    if team_name is not None:
        if not isinstance(team_name, str):
            return None, "teamName must be text."
        cleaned_name = team_name.strip() or None
        if cleaned_name and len(cleaned_name) > 100:
            return None, "teamName must be 100 characters or fewer."

    cleaned_members = []
    if team_members is not None:
        parsed = team_members
        if isinstance(team_members, str):
            raw = team_members.strip()
            if raw:
                try:
                    parsed = json.loads(raw)
                except ValueError:
                    return None, "teamMembers must be valid JSON."
            else:
                parsed = []
        if not isinstance(parsed, list):
            return None, "teamMembers must be a list."
        if len(parsed) > 20:
            return None, "teamMembers cannot exceed 20 entries."
        cleaned_members = parsed

    return {"teamName": cleaned_name, "teamMembers": cleaned_members}, None


def _clean_optional_str(data, key, max_len, label):
    val = data.get(key)
    if val is None:
        return None, None
    if not isinstance(val, str):
        return None, f"{label} must be text."
    cleaned = val.strip()
    if len(cleaned) > max_len:
        return None, f"{label} must be {max_len} characters or fewer."
    return cleaned or None, None


def validate_register_payload(data):
    """Validate POST /api/auth/register JSON body."""
    if not isinstance(data, dict):
        return None, "Invalid JSON body."

    name = data.get("name")
    if not isinstance(name, str) or len(name.strip()) < 2:
        return None, "Name must be at least 2 characters."
    name = name.strip()
    if len(name) > 100:
        return None, "Name must be 100 characters or fewer."

    college_id_raw = data.get("collegeId")
    college_id = None
    if college_id_raw not in (None, ""):
        if isinstance(college_id_raw, str) and college_id_raw.strip().lower() == "other":
            college_id = None
        elif isinstance(college_id_raw, bool):
            return None, "Invalid collegeId."
        else:
            try:
                college_id = int(college_id_raw)
            except (TypeError, ValueError):
                return None, "Invalid collegeId."
            if college_id <= 0:
                return None, "Invalid collegeId."

    college_name_manual, err = _clean_optional_str(data, "collegeNameManual", 150, "College name")
    if err:
        return None, err

    if not college_id and not college_name_manual:
        return None, "College selection is required to register."

    phone, err = _clean_optional_str(data, "phone", 25, "Phone number")
    if err:
        return None, err
    if phone:
        digits = re.sub(r"\D", "", phone)
        if not _PHONE_ALLOWED_RE.match(phone) or not (7 <= len(digits) <= 15):
            return None, "Enter a valid phone number (7 to 15 digits)."

    roll_number, err = _clean_optional_str(data, "rollNumber", 50, "Roll number")
    if err:
        return None, err
    department, err = _clean_optional_str(data, "department", 100, "Department")
    if err:
        return None, err
    year_of_study, err = _clean_optional_str(data, "yearOfStudy", 20, "Year of study")
    if err:
        return None, err
    semester, err = _clean_optional_str(data, "semester", 20, "Semester")
    if err:
        return None, err

    return {
        "name": name,
        "collegeId": college_id,
        "collegeNameManual": college_name_manual,
        "rollNumber": roll_number,
        "department": department,
        "yearOfStudy": year_of_study,
        "semester": semester,
        "phone": phone,
    }, None
