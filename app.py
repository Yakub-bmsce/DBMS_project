"""Event Student Reservation & Analytics System - Flask Application."""

import csv
import io
import secrets
import smtplib
from datetime import date, datetime, time, timedelta
from email.message import EmailMessage
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from mysql.connector import Error as MySQLError, IntegrityError

from config import Config
from database.db import get_db_cursor
from utils.auth import (
    admin_api_required,
    admin_page_required,
    hash_password,
    student_api_required,
    student_page_required,
    verify_password,
)
from utils.validators import (
    validate_admin_profile_update,
    validate_event_payload,
    validate_login,
    validate_student_profile_update,
    validate_student_signup,
)

app = Flask(__name__)
app.config.from_object(Config)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# ---------------------------------------------------------------------------
# Serialization Helpers
# ---------------------------------------------------------------------------
def _format_date(val):
    if isinstance(val, (date, datetime)):
        return val.strftime("%Y-%m-%d")
    return str(val) if val is not None else None


def _format_time(val):
    if isinstance(val, timedelta):
        total_seconds = int(val.total_seconds())
        hours = (total_seconds // 3600) % 24
        minutes = (total_seconds % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"
    if isinstance(val, time):
        return val.strftime("%H:%M")
    if isinstance(val, str) and len(val) >= 5:
        return val[:5]
    return str(val) if val is not None else None


def _format_timestamp(val):
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M")
    return str(val) if val is not None else None


def _serialize_event(row):
    deadline_val = row.get("registration_deadline")
    deadline_str = _format_date(deadline_val)
    is_deadline_passed = False
    if isinstance(deadline_val, date):
        is_deadline_passed = date.today() > deadline_val
    elif isinstance(deadline_str, str) and len(deadline_str) == 10:
        try:
            is_deadline_passed = date.today() > datetime.strptime(deadline_str, "%Y-%m-%d").date()
        except ValueError:
            is_deadline_passed = False

    return {
        "event_id": row["event_id"],
        "title": row["title"],
        "description": row["description"],
        "category": row["category"],
        "event_date": _format_date(row["event_date"]),
        "event_time": _format_time(row["event_time"]),
        "venue": row["venue"],
        "registration_deadline": deadline_str,
        "is_deadline_passed": is_deadline_passed,
        "capacity": int(row["capacity"]),
        "confirmed_count": int(row.get("confirmed_count") or 0),
        "remaining_seats": int(row.get("remaining_seats") or 0),
        "is_registered": bool(row.get("is_registered", False)),
    }


# ---------------------------------------------------------------------------
# Page Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    if session.get("role") == "student":
        return redirect(url_for("student_dashboard_page"))
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard_page"))
    return redirect(url_for("student_login_page"))


@app.route("/student/signup")
def student_signup_page():
    if session.get("role") == "student":
        return redirect(url_for("student_dashboard_page"))
    return render_template("student_signup.html")


@app.route("/student/login")
def student_login_page():
    if session.get("role") == "student":
        return redirect(url_for("student_dashboard_page"))
    return render_template("student_login.html")


@app.route("/student/dashboard")
@student_page_required
def student_dashboard_page():
    return render_template("student_dashboard.html")


@app.route("/admin/login")
def admin_login_page():
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard_page"))
    return render_template("admin_login.html")


@app.route("/admin/dashboard")
@admin_page_required
def admin_dashboard_page():
    return render_template("admin_dashboard.html")


@app.route("/logout")
def logout_page():
    session.clear()
    return redirect(url_for("index"))


@app.route("/forgot-password")
def forgot_password_page():
    role = request.args.get("role", "student")
    if role not in ("student", "admin"):
        role = "student"
    return render_template("forgot_password.html", default_role=role)


# ---------------------------------------------------------------------------
# Authentication APIs
# ---------------------------------------------------------------------------
@app.route("/api/student/signup", methods=["POST"])
def api_student_signup():
    payload = request.get_json(silent=True) or {}
    cleaned, error = validate_student_signup(payload)
    if error:
        return jsonify({"error": error}), 400

    pw_hash = hash_password(cleaned["password"])

    try:
        with get_db_cursor(commit=True) as (cursor, _):
            cursor.execute(
                "SELECT student_id, email, usn FROM students WHERE email = %s OR usn = %s",
                (cleaned["email"], cleaned["usn"]),
            )
            existing = cursor.fetchone()
            if existing:
                if existing["email"] == cleaned["email"]:
                    return jsonify({"error": "An account with this email already exists."}), 409
                return jsonify({"error": "This USN is already registered."}), 409

            cursor.execute(
                """
                INSERT INTO students (name, usn, email, password_hash, department)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    cleaned["name"],
                    cleaned["usn"],
                    cleaned["email"],
                    pw_hash,
                    cleaned["department"],
                ),
            )
            student_id = cursor.lastrowid
    except IntegrityError:
        return jsonify({"error": "Email or USN is already registered."}), 409

    session.clear()
    session["role"] = "student"
    session["user_id"] = student_id
    session["user_name"] = cleaned["name"]
    session["user_email"] = cleaned["email"]
    session["usn"] = cleaned["usn"]
    session["department"] = cleaned["department"]

    return jsonify({"message": "Signup successful.", "redirect": url_for("student_dashboard_page")}), 201


@app.route("/api/student/login", methods=["POST"])
def api_student_login():
    payload = request.get_json(silent=True) or {}
    cleaned, error = validate_login(payload)
    if error:
        return jsonify({"error": error}), 400

    with get_db_cursor() as (cursor, _):
        cursor.execute(
            """
            SELECT student_id, name, usn, email, password_hash, department
            FROM students
            WHERE email = %s
            """,
            (cleaned["email"],),
        )
        student = cursor.fetchone()

    if not student or not verify_password(student["password_hash"], cleaned["password"]):
        return jsonify({"error": "Invalid email or password."}), 401

    session.clear()
    session["role"] = "student"
    session["user_id"] = student["student_id"]
    session["user_name"] = student["name"]
    session["user_email"] = student["email"]
    session["usn"] = student["usn"]
    session["department"] = student["department"]

    return jsonify({"message": "Login successful.", "redirect": url_for("student_dashboard_page")}), 200


@app.route("/api/admin/login", methods=["POST"])
def api_admin_login():
    payload = request.get_json(silent=True) or {}
    cleaned, error = validate_login(payload)
    if error:
        return jsonify({"error": error}), 400

    with get_db_cursor() as (cursor, _):
        cursor.execute(
            "SELECT admin_id, name, email, password_hash FROM admins WHERE email = %s",
            (cleaned["email"],),
        )
        admin = cursor.fetchone()

    if not admin or not verify_password(admin["password_hash"], cleaned["password"]):
        return jsonify({"error": "Invalid admin email or password."}), 401

    session.clear()
    session["role"] = "admin"
    session["user_id"] = admin["admin_id"]
    session["user_name"] = admin["name"]
    session["user_email"] = admin["email"]

    return jsonify({"message": "Admin login successful.", "redirect": url_for("admin_dashboard_page")}), 200


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."}), 200


def _send_otp_email(to_email: str, otp_code: str, role: str) -> bool:
    """Send OTP via SMTP if configured; otherwise log for local demo mode."""
    if Config.SMTP_HOST and Config.SMTP_USER and Config.SMTP_PASSWORD:
        msg = EmailMessage()
        msg["Subject"] = "CampusEvents - Password Reset OTP"
        msg["From"] = Config.SMTP_FROM or Config.SMTP_USER
        msg["To"] = to_email
        msg.set_content(
            f"Hello,\n\nYour password reset OTP for your {role} account is: {otp_code}\n"
            "This OTP expires in 10 minutes.\n\n- CampusEvents"
        )
        with smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT, timeout=10) as server:
            server.starttls()
            server.login(Config.SMTP_USER, Config.SMTP_PASSWORD)
            server.send_message(msg)
        return True

    app.logger.info("[LOCAL DEMO OTP] role=%s email=%s otp=%s", role, to_email, otp_code)
    return False


@app.route("/api/auth/forgot-password", methods=["POST"])
def api_forgot_password():
    payload = request.get_json(silent=True) or {}
    role = (payload.get("role") or "student").strip().lower()
    email = (payload.get("email") or "").strip().lower()

    if role not in ("student", "admin"):
        return jsonify({"error": "Invalid role selected."}), 400
    if not email:
        return jsonify({"error": "Email address is required."}), 400

    table = "students" if role == "student" else "admins"
    id_col = "student_id" if role == "student" else "admin_id"

    with get_db_cursor(commit=True) as (cursor, _):
        cursor.execute(f"SELECT {id_col} FROM {table} WHERE email = %s", (email,))
        if not cursor.fetchone():
            return jsonify({"error": f"No {role} account found with that email."}), 404

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        cursor.execute(
            "UPDATE password_reset_otps SET is_used = TRUE WHERE role = %s AND email = %s AND is_used = FALSE",
            (role, email),
        )
        cursor.execute(
            """
            INSERT INTO password_reset_otps (role, email, otp_code, expires_at)
            VALUES (%s, %s, %s, DATE_ADD(NOW(), INTERVAL 10 MINUTE))
            """,
            (role, email, otp_code),
        )

    try:
        email_sent = _send_otp_email(email, otp_code, role)
    except Exception as exc:
        app.logger.error("Failed to send OTP email: %s", exc)
        return jsonify({"error": "Failed to send OTP email. Check SMTP settings in .env."}), 500

    if email_sent:
        return jsonify({"message": "OTP sent to your email address.", "email_sent": True}), 200
    return (
        jsonify(
            {
                "message": "OTP generated (local demo mode — configure SMTP in .env to send real emails).",
                "email_sent": False,
                "demo_otp": otp_code,
            }
        ),
        200,
    )


@app.route("/api/auth/reset-password", methods=["POST"])
def api_reset_password():
    payload = request.get_json(silent=True) or {}
    role = (payload.get("role") or "student").strip().lower()
    email = (payload.get("email") or "").strip().lower()
    otp = (payload.get("otp") or "").strip()
    new_password = payload.get("new_password") or ""

    if role not in ("student", "admin"):
        return jsonify({"error": "Invalid role selected."}), 400
    if not email or not otp:
        return jsonify({"error": "Email and OTP are required."}), 400
    if len(new_password) < 6:
        return jsonify({"error": "New password must be at least 6 characters."}), 400

    table = "students" if role == "student" else "admins"
    pw_hash = hash_password(new_password)

    with get_db_cursor(commit=True) as (cursor, _):
        cursor.execute(
            """
            SELECT otp_id
            FROM password_reset_otps
            WHERE role = %s AND email = %s AND otp_code = %s AND is_used = FALSE AND expires_at >= NOW()
            ORDER BY otp_id DESC
            LIMIT 1
            FOR UPDATE
            """,
            (role, email, otp),
        )
        otp_row = cursor.fetchone()
        if not otp_row:
            return jsonify({"error": "Invalid or expired OTP."}), 400

        cursor.execute(
            "UPDATE password_reset_otps SET is_used = TRUE WHERE otp_id = %s",
            (otp_row["otp_id"],),
        )
        cursor.execute(
            f"UPDATE {table} SET password_hash = %s WHERE email = %s",
            (pw_hash, email),
        )

    redirect_url = url_for("student_login_page" if role == "student" else "admin_login_page")
    return jsonify({"message": "Password reset successful. You can now log in.", "redirect": redirect_url}), 200


# ---------------------------------------------------------------------------
# Profile & Credential Update APIs (Student & Admin)
# ---------------------------------------------------------------------------
@app.route("/api/student/profile", methods=["GET", "PUT"])
@student_api_required
def api_student_profile():
    student_id = session["user_id"]

    if request.method == "GET":
        with get_db_cursor() as (cursor, _):
            cursor.execute(
                "SELECT student_id, name, usn, email, department FROM students WHERE student_id = %s",
                (student_id,),
            )
            student = cursor.fetchone()
        if not student:
            return jsonify({"error": "Student not found."}), 404
        return jsonify({"profile": student}), 200

    payload = request.get_json(silent=True) or {}
    cleaned, error = validate_student_profile_update(payload)
    if error:
        return jsonify({"error": error}), 400

    with get_db_cursor(commit=True) as (cursor, _):
        cursor.execute(
            "SELECT student_id, password_hash FROM students WHERE student_id = %s FOR UPDATE",
            (student_id,),
        )
        current = cursor.fetchone()
        if not current:
            return jsonify({"error": "Student not found."}), 404

        if cleaned["new_password"] and not verify_password(
            current["password_hash"], cleaned["current_password"]
        ):
            return jsonify({"error": "Current password is incorrect."}), 401

        cursor.execute(
            """
            SELECT student_id, email, usn
            FROM students
            WHERE (email = %s OR usn = %s) AND student_id != %s
            """,
            (cleaned["email"], cleaned["usn"], student_id),
        )
        dup = cursor.fetchone()
        if dup:
            if dup["email"] == cleaned["email"]:
                return jsonify({"error": "Another account already uses this email."}), 409
            return jsonify({"error": "Another account already uses this USN."}), 409

        new_hash = (
            hash_password(cleaned["new_password"])
            if cleaned["new_password"]
            else current["password_hash"]
        )
        cursor.execute(
            """
            UPDATE students
            SET name = %s, usn = %s, email = %s, department = %s, password_hash = %s
            WHERE student_id = %s
            """,
            (
                cleaned["name"],
                cleaned["usn"],
                cleaned["email"],
                cleaned["department"],
                new_hash,
                student_id,
            ),
        )

    session["user_name"] = cleaned["name"]
    session["user_email"] = cleaned["email"]
    session["usn"] = cleaned["usn"]
    session["department"] = cleaned["department"]
    return jsonify({"message": "Student profile updated successfully."}), 200


@app.route("/api/admin/profile", methods=["GET", "PUT"])
@admin_api_required
def api_admin_profile():
    admin_id = session["user_id"]

    if request.method == "GET":
        with get_db_cursor() as (cursor, _):
            cursor.execute(
                "SELECT admin_id, name, email FROM admins WHERE admin_id = %s",
                (admin_id,),
            )
            admin = cursor.fetchone()
        if not admin:
            return jsonify({"error": "Admin not found."}), 404
        return jsonify({"profile": admin}), 200

    payload = request.get_json(silent=True) or {}
    cleaned, error = validate_admin_profile_update(payload)
    if error:
        return jsonify({"error": error}), 400

    with get_db_cursor(commit=True) as (cursor, _):
        cursor.execute(
            "SELECT admin_id, password_hash FROM admins WHERE admin_id = %s FOR UPDATE",
            (admin_id,),
        )
        current = cursor.fetchone()
        if not current:
            return jsonify({"error": "Admin not found."}), 404

        if cleaned["new_password"] and not verify_password(
            current["password_hash"], cleaned["current_password"]
        ):
            return jsonify({"error": "Current password is incorrect."}), 401

        cursor.execute(
            "SELECT admin_id FROM admins WHERE email = %s AND admin_id != %s",
            (cleaned["email"], admin_id),
        )
        if cursor.fetchone():
            return jsonify({"error": "Another admin already uses this email."}), 409

        new_hash = (
            hash_password(cleaned["new_password"])
            if cleaned["new_password"]
            else current["password_hash"]
        )
        cursor.execute(
            """
            UPDATE admins
            SET name = %s, email = %s, password_hash = %s
            WHERE admin_id = %s
            """,
            (cleaned["name"], cleaned["email"], new_hash, admin_id),
        )

    session["user_name"] = cleaned["name"]
    session["user_email"] = cleaned["email"]
    return jsonify({"message": "Admin profile updated successfully."}), 200


# ---------------------------------------------------------------------------
# Public & Student Event / Registration APIs
# ---------------------------------------------------------------------------
@app.route("/api/events", methods=["GET"])
def api_list_events():
    student_id = session.get("user_id") if session.get("role") == "student" else None

    with get_db_cursor() as (cursor, _):
        cursor.execute(
            """
            SELECT
                e.event_id,
                e.title,
                e.description,
                e.category,
                e.event_date,
                e.event_time,
                e.venue,
                e.registration_deadline,
                e.capacity,
                COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_count,
                (e.capacity - COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END)) AS remaining_seats,
                MAX(CASE WHEN r.student_id = %s AND r.status = 'CONFIRMED' THEN 1 ELSE 0 END) AS is_registered
            FROM events e
            LEFT JOIN registrations r ON e.event_id = r.event_id
            GROUP BY
                e.event_id, e.title, e.description, e.category,
                e.event_date, e.event_time, e.venue, e.registration_deadline, e.capacity
            ORDER BY e.event_date ASC, e.event_time ASC
            """,
            (student_id or -1,),
        )
        rows = cursor.fetchall()

    return jsonify({"events": [_serialize_event(row) for row in rows]}), 200


@app.route("/api/student/events/<int:event_id>/register", methods=["POST"])
@student_api_required
def api_register_event(event_id):
    student_id = session["user_id"]

    with get_db_cursor(commit=True) as (cursor, _):
        # Lock event row to prevent race conditions when seats are nearly full
        cursor.execute(
            "SELECT event_id, title, capacity, registration_deadline FROM events WHERE event_id = %s FOR UPDATE",
            (event_id,),
        )
        event = cursor.fetchone()
        if not event:
            return jsonify({"error": "Event not found."}), 404

        if event.get("registration_deadline") and date.today() > event["registration_deadline"]:
            return jsonify({"error": "Registration closed: deadline has passed."}), 409

        cursor.execute(
            """
            SELECT registration_id, status
            FROM registrations
            WHERE student_id = %s AND event_id = %s
            FOR UPDATE
            """,
            (student_id, event_id),
        )
        existing_reg = cursor.fetchone()
        if existing_reg and existing_reg["status"] == "CONFIRMED":
            return jsonify({"error": "You have already registered for this event."}), 409

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM registrations WHERE event_id = %s AND status = 'CONFIRMED'",
            (event_id,),
        )
        confirmed_count = int(cursor.fetchone()["cnt"])
        if confirmed_count >= int(event["capacity"]):
            return jsonify({"error": "Registration closed: event capacity is full."}), 409

        if existing_reg:
            cursor.execute(
                """
                UPDATE registrations
                SET status = 'CONFIRMED', registered_at = CURRENT_TIMESTAMP, cancelled_at = NULL
                WHERE registration_id = %s
                """,
                (existing_reg["registration_id"],),
            )
        else:
            cursor.execute(
                """
                INSERT INTO registrations (student_id, event_id, status)
                VALUES (%s, %s, 'CONFIRMED')
                """,
                (student_id, event_id),
            )

    return jsonify({"message": f"Successfully registered for '{event['title']}'."}), 201


@app.route("/api/student/registrations", methods=["GET"])
@student_api_required
def api_student_registrations():
    student_id = session["user_id"]

    with get_db_cursor() as (cursor, _):
        cursor.execute(
            """
            SELECT
                r.registration_id,
                r.status,
                r.registered_at,
                r.cancelled_at,
                e.event_id,
                e.title,
                e.category,
                e.event_date,
                e.event_time,
                e.venue,
                e.capacity
            FROM registrations r
            INNER JOIN events e ON r.event_id = e.event_id
            WHERE r.student_id = %s
            ORDER BY r.registered_at DESC
            """,
            (student_id,),
        )
        rows = cursor.fetchall()

    registrations = [
        {
            "registration_id": row["registration_id"],
            "status": row["status"],
            "registered_at": _format_timestamp(row["registered_at"]),
            "cancelled_at": _format_timestamp(row["cancelled_at"]),
            "event_id": row["event_id"],
            "title": row["title"],
            "category": row["category"],
            "event_date": _format_date(row["event_date"]),
            "event_time": _format_time(row["event_time"]),
            "venue": row["venue"],
            "capacity": int(row["capacity"]),
        }
        for row in rows
    ]
    return jsonify({"registrations": registrations}), 200


@app.route("/api/student/registrations/<int:registration_id>/cancel", methods=["POST"])
@student_api_required
def api_cancel_registration(registration_id):
    student_id = session["user_id"]

    with get_db_cursor(commit=True) as (cursor, _):
        cursor.execute(
            """
            SELECT registration_id, status
            FROM registrations
            WHERE registration_id = %s AND student_id = %s
            FOR UPDATE
            """,
            (registration_id, student_id),
        )
        reg = cursor.fetchone()
        if not reg:
            return jsonify({"error": "Registration not found."}), 404
        if reg["status"] == "CANCELLED":
            return jsonify({"error": "Registration is already cancelled."}), 400

        cursor.execute(
            """
            UPDATE registrations
            SET status = 'CANCELLED', cancelled_at = CURRENT_TIMESTAMP
            WHERE registration_id = %s
            """,
            (registration_id,),
        )

    return jsonify({"message": "Registration cancelled successfully."}), 200


# ---------------------------------------------------------------------------
# Admin Event Management, Student & Registration Directory, and Analytics APIs
# ---------------------------------------------------------------------------
@app.route("/api/admin/events", methods=["POST"])
@admin_api_required
def api_admin_create_event():
    payload = request.get_json(silent=True) or {}
    cleaned, error = validate_event_payload(payload)
    if error:
        return jsonify({"error": error}), 400

    with get_db_cursor(commit=True) as (cursor, _):
        cursor.execute(
            """
            INSERT INTO events (title, description, category, event_date, event_time, venue, registration_deadline, capacity, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                cleaned["title"],
                cleaned["description"],
                cleaned["category"],
                cleaned["event_date"],
                cleaned["event_time"],
                cleaned["venue"],
                cleaned["registration_deadline"],
                cleaned["capacity"],
                session["user_id"],
            ),
        )
        event_id = cursor.lastrowid

    return jsonify({"message": "Event created successfully.", "event_id": event_id}), 201


@app.route("/api/admin/events/upload", methods=["POST"])
@admin_api_required
def api_admin_upload_events():
    """Bulk-create events from an uploaded CSV file."""
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Please select a CSV file to upload."}), 400
    if not uploaded.filename.lower().endswith(".csv"):
        return jsonify({"error": "Only .csv files are supported."}), 400

    try:
        content = uploaded.stream.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        return jsonify({"error": "CSV file must be UTF-8 encoded."}), 400

    reader = csv.DictReader(io.StringIO(content))
    required_cols = {"title", "description", "event_date", "event_time", "venue", "capacity"}
    if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
        return (
            jsonify(
                {
                    "error": (
                        "CSV must include headers: title, description, category, "
                        "event_date (YYYY-MM-DD), event_time (HH:MM), venue, capacity."
                    )
                }
            ),
            400,
        )

    cleaned_rows = []
    for idx, row in enumerate(reader, start=2):
        cleaned, error = validate_event_payload(row)
        if error:
            return jsonify({"error": f"Row {idx}: {error}"}), 400
        cleaned_rows.append(cleaned)

    if not cleaned_rows:
        return jsonify({"error": "CSV file contains no event rows."}), 400

    with get_db_cursor(commit=True) as (cursor, _):
        for item in cleaned_rows:
            cursor.execute(
                """
                INSERT INTO events (title, description, category, event_date, event_time, venue, registration_deadline, capacity, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    item["title"],
                    item["description"],
                    item["category"],
                    item["event_date"],
                    item["event_time"],
                    item["venue"],
                    item["registration_deadline"],
                    item["capacity"],
                    session["user_id"],
                ),
            )

    return jsonify({"message": f"Successfully uploaded {len(cleaned_rows)} event(s)."}), 201


@app.route("/api/admin/events/<int:event_id>", methods=["PUT"])
@admin_api_required
def api_admin_update_event(event_id):
    payload = request.get_json(silent=True) or {}
    cleaned, error = validate_event_payload(payload)
    if error:
        return jsonify({"error": error}), 400

    with get_db_cursor(commit=True) as (cursor, _):
        cursor.execute("SELECT event_id FROM events WHERE event_id = %s FOR UPDATE", (event_id,))
        if not cursor.fetchone():
            return jsonify({"error": "Event not found."}), 404

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM registrations WHERE event_id = %s AND status = 'CONFIRMED'",
            (event_id,),
        )
        confirmed_count = int(cursor.fetchone()["cnt"])
        if cleaned["capacity"] < confirmed_count:
            return (
                jsonify(
                    {
                        "error": (
                            f"Capacity ({cleaned['capacity']}) cannot be less than "
                            f"confirmed registrations ({confirmed_count})."
                        )
                    }
                ),
                400,
            )

        cursor.execute(
            """
            UPDATE events
            SET title = %s,
                description = %s,
                category = %s,
                event_date = %s,
                event_time = %s,
                venue = %s,
                registration_deadline = %s,
                capacity = %s
            WHERE event_id = %s
            """,
            (
                cleaned["title"],
                cleaned["description"],
                cleaned["category"],
                cleaned["event_date"],
                cleaned["event_time"],
                cleaned["venue"],
                cleaned["registration_deadline"],
                cleaned["capacity"],
                event_id,
            ),
        )

    return jsonify({"message": "Event updated successfully."}), 200


@app.route("/api/admin/events/<int:event_id>", methods=["DELETE"])
@admin_api_required
def api_admin_delete_event(event_id):
    with get_db_cursor(commit=True) as (cursor, _):
        cursor.execute("DELETE FROM events WHERE event_id = %s", (event_id,))
        if cursor.rowcount == 0:
            return jsonify({"error": "Event not found."}), 404

    return jsonify({"message": "Event deleted successfully."}), 200


@app.route("/api/admin/students", methods=["GET"])
@admin_api_required
def api_admin_list_students():
    with get_db_cursor() as (cursor, _):
        cursor.execute(
            """
            SELECT
                s.student_id,
                s.name,
                s.usn,
                s.email,
                s.department,
                s.created_at,
                COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_registrations
            FROM students s
            LEFT JOIN registrations r ON s.student_id = r.student_id
            GROUP BY s.student_id, s.name, s.usn, s.email, s.department, s.created_at
            ORDER BY s.created_at DESC
            """
        )
        rows = cursor.fetchall()

    students = [
        {
            "student_id": row["student_id"],
            "name": row["name"],
            "usn": row["usn"],
            "email": row["email"],
            "department": row["department"],
            "created_at": _format_timestamp(row["created_at"]),
            "confirmed_registrations": int(row["confirmed_registrations"]),
        }
        for row in rows
    ]
    return jsonify({"students": students}), 200


@app.route("/api/admin/registrations", methods=["GET"])
@admin_api_required
def api_admin_list_registrations():
    event_id = request.args.get("event_id", type=int)
    status = request.args.get("status", type=str)

    conditions = []
    params = []
    if event_id:
        conditions.append("r.event_id = %s")
        params.append(event_id)
    if status in ("CONFIRMED", "CANCELLED"):
        conditions.append("r.status = %s")
        params.append(status)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    with get_db_cursor() as (cursor, _):
        cursor.execute(
            f"""
            SELECT
                r.registration_id,
                r.status,
                r.registered_at,
                r.cancelled_at,
                s.student_id,
                s.name AS student_name,
                s.usn,
                s.email AS student_email,
                s.department,
                e.event_id,
                e.title AS event_title,
                e.event_date,
                e.venue
            FROM registrations r
            INNER JOIN students s ON r.student_id = s.student_id
            INNER JOIN events e ON r.event_id = e.event_id
            {where_clause}
            ORDER BY r.registered_at DESC
            """,
            tuple(params),
        )
        rows = cursor.fetchall()

    registrations = [
        {
            "registration_id": row["registration_id"],
            "status": row["status"],
            "registered_at": _format_timestamp(row["registered_at"]),
            "cancelled_at": _format_timestamp(row["cancelled_at"]),
            "student_id": row["student_id"],
            "student_name": row["student_name"],
            "usn": row["usn"],
            "student_email": row["student_email"],
            "department": row["department"],
            "event_id": row["event_id"],
            "event_title": row["event_title"],
            "event_date": _format_date(row["event_date"]),
            "venue": row["venue"],
        }
        for row in rows
    ]
    return jsonify({"registrations": registrations}), 200


@app.route("/api/admin/analytics", methods=["GET"])
@admin_api_required
def api_admin_analytics():
    with get_db_cursor() as (cursor, _):
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_events,
                COALESCE(SUM(capacity), 0) AS total_capacity,
                COALESCE(MIN(capacity), 0) AS min_capacity,
                COALESCE(MAX(capacity), 0) AS max_capacity,
                COALESCE(ROUND(AVG(capacity), 1), 0) AS avg_capacity
            FROM events
            """
        )
        ev_stats = cursor.fetchone()

        cursor.execute("SELECT COUNT(*) AS total_students FROM students")
        st_stats = cursor.fetchone()

        cursor.execute(
            """
            SELECT
                COUNT(CASE WHEN status = 'CONFIRMED' THEN 1 END) AS total_confirmed,
                COUNT(CASE WHEN status = 'CANCELLED' THEN 1 END) AS total_cancelled
            FROM registrations
            """
        )
        reg_stats = cursor.fetchone()

        cursor.execute(
            """
            SELECT
                event_id, title, category, event_date, event_time, venue,
                capacity, confirmed_count, cancelled_count, remaining_seats, occupancy_percent
            FROM vw_event_analytics
            ORDER BY confirmed_count DESC, event_date ASC
            """
        )
        event_rows = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                s.department,
                COUNT(DISTINCT s.student_id) AS student_count,
                COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_registrations
            FROM students s
            LEFT JOIN registrations r ON s.student_id = r.student_id
            GROUP BY s.department
            ORDER BY confirmed_registrations DESC, student_count DESC
            """
        )
        dept_rows = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                e.category,
                COUNT(DISTINCT e.event_id) AS event_count,
                COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_registrations
            FROM events e
            LEFT JOIN registrations r ON e.event_id = r.event_id
            GROUP BY e.category
            ORDER BY confirmed_registrations DESC
            """
        )
        cat_rows = cursor.fetchall()

        # Events with zero active registrations (LEFT JOIN + GROUP BY + HAVING)
        cursor.execute(
            """
            SELECT
                e.event_id,
                e.title,
                e.category,
                e.event_date,
                e.capacity
            FROM events e
            LEFT JOIN registrations r
                ON e.event_id = r.event_id AND r.status = 'CONFIRMED'
            GROUP BY e.event_id, e.title, e.category, e.event_date, e.capacity
            HAVING COUNT(r.registration_id) = 0
            ORDER BY e.event_date ASC
            """
        )
        zero_reg_rows = cursor.fetchall()

        # Events with active registrations above average (Subquery + AVG + HAVING)
        cursor.execute(
            """
            SELECT
                e.event_id,
                e.title,
                e.category,
                COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_count
            FROM events e
            LEFT JOIN registrations r ON e.event_id = r.event_id
            GROUP BY e.event_id, e.title, e.category
            HAVING confirmed_count > (
                SELECT COALESCE(AVG(event_cnt), 0)
                FROM (
                    SELECT COUNT(CASE WHEN r2.status = 'CONFIRMED' THEN 1 END) AS event_cnt
                    FROM events e2
                    LEFT JOIN registrations r2 ON e2.event_id = r2.event_id
                    GROUP BY e2.event_id
                ) AS event_totals
            )
            ORDER BY confirmed_count DESC
            """
        )
        above_avg_rows = cursor.fetchall()

        # Students registered for multiple events (INNER JOIN + GROUP BY + HAVING)
        cursor.execute(
            """
            SELECT
                s.student_id,
                s.usn,
                s.name,
                s.department,
                COUNT(r.registration_id) AS active_event_count
            FROM students s
            INNER JOIN registrations r ON s.student_id = r.student_id
            WHERE r.status = 'CONFIRMED'
            GROUP BY s.student_id, s.usn, s.name, s.department
            HAVING COUNT(r.registration_id) > 1
            ORDER BY active_event_count DESC, s.name ASC
            """
        )
        multi_student_rows = cursor.fetchall()

    total_events = int(ev_stats["total_events"] or 0)
    total_capacity = int(ev_stats["total_capacity"] or 0)
    total_confirmed = int(reg_stats["total_confirmed"] or 0)
    overall_occupancy = round((total_confirmed * 100.0) / total_capacity, 2) if total_capacity > 0 else 0.0
    avg_reg_per_event = round(total_confirmed / total_events, 2) if total_events > 0 else 0.0
    top_dept = dept_rows[0]["department"] if dept_rows and dept_rows[0]["confirmed_registrations"] > 0 else "N/A"

    return (
        jsonify(
            {
                "summary": {
                    "total_events": total_events,
                    "total_students": int(st_stats["total_students"] or 0),
                    "total_confirmed_registrations": total_confirmed,
                    "total_cancelled_registrations": int(reg_stats["total_cancelled"] or 0),
                    "total_capacity": total_capacity,
                    "min_event_capacity": int(ev_stats["min_capacity"] or 0),
                    "max_event_capacity": int(ev_stats["max_capacity"] or 0),
                    "avg_event_capacity": float(ev_stats["avg_capacity"] or 0),
                    "avg_registrations_per_event": avg_reg_per_event,
                    "overall_occupancy_percent": overall_occupancy,
                    "top_department": top_dept,
                },
                "events_breakdown": [
                    {
                        "event_id": r["event_id"],
                        "title": r["title"],
                        "category": r["category"],
                        "event_date": _format_date(r["event_date"]),
                        "event_time": _format_time(r["event_time"]),
                        "venue": r["venue"],
                        "capacity": int(r["capacity"]),
                        "confirmed_count": int(r["confirmed_count"]),
                        "cancelled_count": int(r["cancelled_count"]),
                        "remaining_seats": int(r["remaining_seats"]),
                        "occupancy_percent": float(r["occupancy_percent"] or 0),
                    }
                    for r in event_rows
                ],
                "department_participation": [
                    {
                        "department": r["department"],
                        "student_count": int(r["student_count"]),
                        "confirmed_registrations": int(r["confirmed_registrations"]),
                    }
                    for r in dept_rows
                ],
                "category_breakdown": [
                    {
                        "category": r["category"],
                        "event_count": int(r["event_count"]),
                        "confirmed_registrations": int(r["confirmed_registrations"]),
                    }
                    for r in cat_rows
                ],
                "zero_registration_events": [
                    {
                        "event_id": r["event_id"],
                        "title": r["title"],
                        "category": r["category"],
                        "event_date": _format_date(r["event_date"]),
                        "capacity": int(r["capacity"]),
                    }
                    for r in zero_reg_rows
                ],
                "above_average_events": [
                    {
                        "event_id": r["event_id"],
                        "title": r["title"],
                        "category": r["category"],
                        "confirmed_count": int(r["confirmed_count"]),
                    }
                    for r in above_avg_rows
                ],
                "multi_event_students": [
                    {
                        "student_id": r["student_id"],
                        "usn": r["usn"],
                        "name": r["name"],
                        "department": r["department"],
                        "active_event_count": int(r["active_event_count"]),
                    }
                    for r in multi_student_rows
                ],
            }
        ),
        200,
    )


# ---------------------------------------------------------------------------
# Global Error Handlers
# ---------------------------------------------------------------------------
@app.errorhandler(MySQLError)
def handle_mysql_error(err):
    app.logger.error("MySQL error: %s", err)
    if request.path.startswith("/api/"):
        return jsonify({"error": "A database error occurred. Please try again."}), 500
    return render_template("student_login.html"), 500


@app.errorhandler(404)
def handle_not_found(err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Requested API endpoint was not found."}), 404
    return redirect(url_for("index"))


@app.errorhandler(405)
def handle_method_not_allowed(err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "HTTP method not allowed on this endpoint."}), 405
    return redirect(url_for("index"))


@app.errorhandler(500)
def handle_internal_error(err):
    app.logger.error("Server error: %s", err)
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error."}), 500
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.DEBUG)
