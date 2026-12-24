"""Unit tests for validators, authentication, and core Flask routes."""

import io
from contextlib import contextmanager
from datetime import date, timedelta
import unittest
from unittest.mock import MagicMock, patch

import app as flask_app
from utils.auth import hash_password, verify_password
from utils.validators import (
    validate_event_payload,
    validate_login,
    validate_student_signup,
)


class ValidatorAndAuthTests(unittest.TestCase):
    def test_password_hashing_and_verification(self):
        raw = "SecurePass@2026"
        hashed = hash_password(raw)
        self.assertNotEqual(raw, hashed)
        self.assertTrue(verify_password(hashed, raw))
        self.assertFalse(verify_password(hashed, "wrong-password"))

    def test_validate_student_signup_success(self):
        cleaned, err = validate_student_signup(
            {
                "name": "Aarav Sharma",
                "usn": "1ms22cs001",
                "email": "AARAV@COLLEGE.EDU",
                "password": "Password123",
                "department": "CSE",
            }
        )
        self.assertIsNone(err)
        self.assertEqual(cleaned["usn"], "1MS22CS001")
        self.assertEqual(cleaned["email"], "aarav@college.edu")

    def test_validate_student_signup_invalid_usn(self):
        cleaned, err = validate_student_signup(
            {
                "name": "Aarav",
                "usn": "12",
                "email": "aarav@college.edu",
                "password": "Password123",
                "department": "CSE",
            }
        )
        self.assertIsNone(cleaned)
        self.assertIn("USN", err)

    def test_validate_login_invalid_email(self):
        cleaned, err = validate_login({"email": "not-an-email", "password": "abc"})
        self.assertIsNone(cleaned)
        self.assertIn("valid email", err)

    def test_validate_event_payload_success(self):
        cleaned, err = validate_event_payload(
            {
                "title": "SQL Workshop",
                "description": "Learn MySQL 8.0",
                "category": "Workshop",
                "event_date": "2027-01-15",
                "event_time": "14:30",
                "venue": "Lab 101",
                "capacity": 50,
            }
        )
        self.assertIsNone(err)
        self.assertEqual(cleaned["event_time"], "14:30:00")
        self.assertEqual(cleaned["capacity"], 50)

    def test_validate_event_payload_invalid_capacity(self):
        cleaned, err = validate_event_payload(
            {
                "title": "SQL Workshop",
                "description": "Learn MySQL 8.0",
                "event_date": "2027-01-15",
                "event_time": "14:30",
                "venue": "Lab 101",
                "capacity": 0,
            }
        )
        self.assertIsNone(cleaned)
        self.assertIn("greater than 0", err)


class RouteTests(unittest.TestCase):
    def setUp(self):
        flask_app.app.config["TESTING"] = True
        self.client = flask_app.app.test_client()

    def test_public_pages_render(self):
        root_resp = self.client.get("/")
        self.assertEqual(root_resp.status_code, 302)
        self.assertIn("/student/login", root_resp.location)

        for route in ["/student/login", "/student/signup", "/admin/login"]:
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200)

    def test_protected_routes_require_auth(self):
        resp_student = self.client.post("/api/student/events/1/register")
        self.assertEqual(resp_student.status_code, 401)

        resp_admin = self.client.get("/api/admin/analytics")
        self.assertEqual(resp_admin.status_code, 401)

    def test_api_list_events(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [
            {
                "event_id": 1,
                "title": "Tech Talk",
                "description": "Database internals",
                "category": "Seminar",
                "event_date": date(2027, 2, 10),
                "event_time": timedelta(hours=10, minutes=30),
                "venue": "Auditorium",
                "capacity": 100,
                "confirmed_count": 25,
                "remaining_seats": 75,
                "is_registered": 0,
            }
        ]

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp = self.client.get("/api/events")

        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(len(data["events"]), 1)
        self.assertEqual(data["events"][0]["event_time"], "10:30")
        self.assertEqual(data["events"][0]["remaining_seats"], 75)

    def test_prevent_duplicate_registration(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [
            {"event_id": 1, "title": "Tech Talk", "capacity": 50},
            {"registration_id": 9, "status": "CONFIRMED"},
        ]

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with self.client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 42

        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp = self.client.post("/api/student/events/1/register")

        self.assertEqual(resp.status_code, 409)
        self.assertIn("already registered", resp.get_json()["error"])

    def test_prevent_registration_when_capacity_full(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [
            {"event_id": 1, "title": "Tech Talk", "capacity": 10},
            None,
            {"cnt": 10},
        ]

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with self.client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 42

        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp = self.client.post("/api/student/events/1/register")

        self.assertEqual(resp.status_code, 409)
        self.assertIn("capacity is full", resp.get_json()["error"])

    def test_admin_csv_event_upload(self):
        mock_cursor = MagicMock()

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with self.client.session_transaction() as sess:
            sess["role"] = "admin"
            sess["user_id"] = 1

        csv_data = (
            "title,description,category,event_date,event_time,venue,capacity\n"
            "Cloud Bootcamp,Learn AWS & Docker,Workshop,2027-03-01,10:00,Lab 105,60\n"
        )
        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp = self.client.post(
                "/api/admin/events/upload",
                data={"file": (io.BytesIO(csv_data.encode("utf-8")), "events.csv")},
                content_type="multipart/form-data",
            )

        self.assertEqual(resp.status_code, 201)
        self.assertIn("1 event(s)", resp.get_json()["message"])

    def test_cancel_registration_success(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"registration_id": 5, "status": "CONFIRMED"}

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with self.client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 42

        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp = self.client.post("/api/student/registrations/5/cancel")

        self.assertEqual(resp.status_code, 200)
        self.assertIn("cancelled successfully", resp.get_json()["message"])

    def test_admin_analytics_endpoint(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [
            {
                "total_events": 2,
                "total_capacity": 100,
                "min_capacity": 40,
                "max_capacity": 60,
                "avg_capacity": 50.0,
            },
            {"total_students": 5},
            {"total_confirmed": 10, "total_cancelled": 1},
        ]
        mock_cursor.fetchall.side_effect = [
            [
                {
                    "event_id": 1,
                    "title": "AI Workshop",
                    "category": "Technical",
                    "event_date": date(2027, 1, 10),
                    "event_time": timedelta(hours=10),
                    "venue": "Hall A",
                    "capacity": 60,
                    "confirmed_count": 10,
                    "cancelled_count": 1,
                    "remaining_seats": 50,
                    "occupancy_percent": 16.67,
                }
            ],
            [{"department": "CSE", "student_count": 3, "confirmed_registrations": 7}],
            [{"category": "Technical", "event_count": 1, "confirmed_registrations": 10}],
            [],
            [{"event_id": 1, "title": "AI Workshop", "category": "Technical", "confirmed_count": 10}],
            [{"student_id": 1, "usn": "1WA25CS101", "name": "Aarav", "department": "CSE", "active_event_count": 2}],
        ]

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with self.client.session_transaction() as sess:
            sess["role"] = "admin"
            sess["user_id"] = 1

        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp = self.client.get("/api/admin/analytics")

        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["summary"]["total_events"], 2)
        self.assertEqual(data["summary"]["top_department"], "CSE")
        self.assertEqual(len(data["above_average_events"]), 1)
        self.assertEqual(len(data["multi_event_students"]), 1)

    def test_student_profile_update(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [
            {"student_id": 42, "password_hash": hash_password("OldPass@1")},
            None,
        ]

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with self.client.session_transaction() as sess:
            sess["role"] = "student"
            sess["user_id"] = 42

        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp = self.client.put(
                "/api/student/profile",
                json={
                    "name": "Yakub Updated",
                    "usn": "1WA25CS138",
                    "email": "yakub@college.edu",
                    "department": "CSE",
                    "current_password": "OldPass@1",
                    "new_password": "NewPass@2",
                },
            )

        self.assertEqual(resp.status_code, 200)
        self.assertIn("updated successfully", resp.get_json()["message"])

    def test_forgot_and_reset_password_otp(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"student_id": 42}

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp1 = self.client.post(
                "/api/auth/forgot-password",
                json={"role": "student", "email": "aarav@college.edu"},
            )
        self.assertEqual(resp1.status_code, 200)
        otp = resp1.get_json()["demo_otp"]
        self.assertEqual(len(otp), 6)

        mock_cursor.fetchone.return_value = {"otp_id": 1}
        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp2 = self.client.post(
                "/api/auth/reset-password",
                json={
                    "role": "student",
                    "email": "aarav@college.edu",
                    "otp": otp,
                    "new_password": "NewPassword@123",
                },
            )
        self.assertEqual(resp2.status_code, 200)
        self.assertIn("Password reset successful", resp2.get_json()["message"])

    def test_admin_profile_update(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [
            {"admin_id": 1, "password_hash": hash_password("Admin@123")},
            None,
        ]

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with self.client.session_transaction() as sess:
            sess["role"] = "admin"
            sess["user_id"] = 1

        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp = self.client.put(
                "/api/admin/profile",
                json={
                    "name": "Chief Admin",
                    "email": "admin@college.edu",
                },
            )

        self.assertEqual(resp.status_code, 200)
        self.assertIn("updated successfully", resp.get_json()["message"])

    def test_forgot_and_reset_password_otp(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"student_id": 42}

        @contextmanager
        def fake_cursor(dictionary=True, commit=False):
            yield mock_cursor, MagicMock()

        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp1 = self.client.post(
                "/api/auth/forgot-password",
                json={"role": "student", "email": "aarav@college.edu"},
            )
        self.assertEqual(resp1.status_code, 200)
        otp = resp1.get_json()["demo_otp"]
        self.assertEqual(len(otp), 6)

        mock_cursor.fetchone.return_value = {"otp_id": 1}
        with patch.object(flask_app, "get_db_cursor", fake_cursor):
            resp2 = self.client.post(
                "/api/auth/reset-password",
                json={
                    "role": "student",
                    "email": "aarav@college.edu",
                    "otp": otp,
                    "new_password": "NewPassword@123",
                },
            )
        self.assertEqual(resp2.status_code, 200)
        self.assertIn("Password reset successful", resp2.get_json()["message"])


if __name__ == "__main__":
    unittest.main()
