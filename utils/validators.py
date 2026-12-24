"""Input validation helpers for student, admin, and event payloads."""

from datetime import datetime
import re

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
USN_REGEX = re.compile(r"^[A-Za-z0-9]{4,20}$")


def validate_student_signup(data: dict):
    """Validate student signup payload. Returns (cleaned_data, error_message)."""
    name = (data.get("name") or "").strip()
    usn = (data.get("usn") or "").strip().upper()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    department = (data.get("department") or "").strip()

    if not name or len(name) < 2:
        return None, "Name must be at least 2 characters."
    if not USN_REGEX.match(usn):
        return None, "USN must be 4-20 alphanumeric characters (e.g., 1MS22CS001)."
    if not EMAIL_REGEX.match(email):
        return None, "Please enter a valid email address."
    if len(password) < 6:
        return None, "Password must be at least 6 characters."
    if not department:
        return None, "Department is required."

    return {
        "name": name,
        "usn": usn,
        "email": email,
        "password": password,
        "department": department,
    }, None


def validate_login(data: dict):
    """Validate email/password login payload. Returns (cleaned_data, error_message)."""
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not EMAIL_REGEX.match(email):
        return None, "Please enter a valid email address."
    if not password:
        return None, "Password is required."

    return {"email": email, "password": password}, None


def validate_event_payload(data: dict):
    """Validate create/update event payload. Returns (cleaned_data, error_message)."""
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    category = (data.get("category") or "General").strip()
    event_date = (data.get("event_date") or "").strip()
    event_time = (data.get("event_time") or "").strip()
    venue = (data.get("venue") or "").strip()
    registration_deadline = (data.get("registration_deadline") or "").strip() or event_date
    capacity_raw = data.get("capacity")

    if not title or len(title) < 3:
        return None, "Event title must be at least 3 characters."
    if not description:
        return None, "Event description is required."
    if not venue:
        return None, "Event venue is required."

    try:
        parsed_event_date = datetime.strptime(event_date, "%Y-%m-%d").date()
    except ValueError:
        return None, "Event date must be in YYYY-MM-DD format."

    try:
        parsed_deadline = datetime.strptime(registration_deadline, "%Y-%m-%d").date()
    except ValueError:
        return None, "Registration deadline must be in YYYY-MM-DD format."

    if parsed_deadline > parsed_event_date:
        return None, "Registration deadline cannot be after the event date."

    # Accept HH:MM or HH:MM:SS
    time_ok = False
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            parsed_time = datetime.strptime(event_time, fmt)
            event_time = parsed_time.strftime("%H:%M:%S")
            time_ok = True
            break
        except ValueError:
            continue
    if not time_ok:
        return None, "Event time must be in HH:MM format."

    try:
        capacity = int(capacity_raw)
    except (TypeError, ValueError):
        return None, "Capacity must be a positive whole number."

    if capacity <= 0:
        return None, "Capacity must be greater than 0."

    return {
        "title": title,
        "description": description,
        "category": category or "General",
        "event_date": event_date,
        "event_time": event_time,
        "venue": venue,
        "registration_deadline": registration_deadline,
        "capacity": capacity,
    }, None


def validate_student_profile_update(data: dict):
    """Validate student profile/credential update payload."""
    name = (data.get("name") or "").strip()
    usn = (data.get("usn") or "").strip().upper()
    email = (data.get("email") or "").strip().lower()
    department = (data.get("department") or "").strip()
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""

    if not name or len(name) < 2:
        return None, "Name must be at least 2 characters."
    if not USN_REGEX.match(usn):
        return None, "USN must be 4-20 alphanumeric characters."
    if not EMAIL_REGEX.match(email):
        return None, "Please enter a valid email address."
    if not department:
        return None, "Department is required."
    if new_password:
        if len(new_password) < 6:
            return None, "New password must be at least 6 characters."
        if not current_password:
            return None, "Current password is required to set a new password."

    return {
        "name": name,
        "usn": usn,
        "email": email,
        "department": department,
        "current_password": current_password,
        "new_password": new_password,
    }, None


def validate_admin_profile_update(data: dict):
    """Validate admin profile/credential update payload."""
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""

    if not name or len(name) < 2:
        return None, "Name must be at least 2 characters."
    if not EMAIL_REGEX.match(email):
        return None, "Please enter a valid email address."
    if new_password:
        if len(new_password) < 6:
            return None, "New password must be at least 6 characters."
        if not current_password:
            return None, "Current password is required to set a new password."

    return {
        "name": name,
        "email": email,
        "current_password": current_password,
        "new_password": new_password,
    }, None
