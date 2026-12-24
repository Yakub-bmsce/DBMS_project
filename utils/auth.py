"""Authentication helpers: password hashing and role-based session guards."""

from functools import wraps
from flask import jsonify, redirect, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(raw_password: str) -> str:
    """Hash a plaintext password using Werkzeug's salted hashing."""
    return generate_password_hash(raw_password)


def verify_password(password_hash: str, raw_password: str) -> bool:
    """Verify a plaintext password against its stored hash."""
    return check_password_hash(password_hash, raw_password)


def student_page_required(fn):
    """Redirect unauthenticated visitors on student pages to student login."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "student" or not session.get("user_id"):
            return redirect(url_for("student_login_page"))
        return fn(*args, **kwargs)

    return wrapper


def admin_page_required(fn):
    """Redirect unauthenticated visitors on admin pages to admin login."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin" or not session.get("user_id"):
            return redirect(url_for("admin_login_page"))
        return fn(*args, **kwargs)

    return wrapper


def student_api_required(fn):
    """Return 401 JSON if the caller is not an authenticated student."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "student" or not session.get("user_id"):
            return jsonify({"error": "Student authentication required."}), 401
        return fn(*args, **kwargs)

    return wrapper


def admin_api_required(fn):
    """Return 401 JSON if the caller is not an authenticated admin."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin" or not session.get("user_id"):
            return jsonify({"error": "Admin authentication required."}), 401
        return fn(*args, **kwargs)

    return wrapper
