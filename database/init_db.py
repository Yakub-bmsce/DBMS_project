"""Initialize MySQL 8.0 schema and seed sample admin, students, events, and registrations."""

from pathlib import Path
import sys

import mysql.connector
from werkzeug.security import generate_password_hash

# Allow running directly as `python database/init_db.py`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import Config  # noqa: E402

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
SEED_PATH = Path(__file__).resolve().parent / "seed.sql"


def execute_sql_file(cursor, path: Path):
    """Execute semicolon-separated SQL statements from a file."""
    sql_text = path.read_text(encoding="utf-8")
    for statement in sql_text.split(";"):
        stmt = statement.strip()
        if stmt:
            cursor.execute(stmt)


def init_database():
    """Create database, tables, view, and seed initial demo records."""
    conn = mysql.connector.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        charset="utf8mb4",
    )
    cursor = conn.cursor()

    try:
        # If database & events table already exist, ensure registration_deadline column exists before views are replaced
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'events'
            """,
            (Config.DB_NAME,),
        )
        if cursor.fetchone()[0] > 0:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'events' AND COLUMN_NAME = 'registration_deadline'
                """,
                (Config.DB_NAME,),
            )
            if cursor.fetchone()[0] == 0:
                cursor.execute(f"USE {Config.DB_NAME}")
                cursor.execute(
                    "ALTER TABLE events ADD COLUMN registration_deadline DATE NULL AFTER venue"
                )
                cursor.execute(
                    "UPDATE events SET registration_deadline = event_date WHERE registration_deadline IS NULL"
                )
                conn.commit()
                print("Added registration_deadline column to events table.")

        print("Applying schema.sql...")
        execute_sql_file(cursor, SCHEMA_PATH)
        conn.commit()

        cursor.execute(f"USE {Config.DB_NAME}")
        cursor.execute(
            "UPDATE events SET registration_deadline = event_date WHERE registration_deadline IS NULL"
        )

        # Seed default admin if not present
        cursor.execute(
            "SELECT admin_id FROM admins WHERE email = %s",
            (Config.DEFAULT_ADMIN_EMAIL,),
        )
        admin_row = cursor.fetchone()
        if not admin_row:
            admin_hash = generate_password_hash(Config.DEFAULT_ADMIN_PASSWORD)
            cursor.execute(
                "INSERT INTO admins (name, email, password_hash) VALUES (%s, %s, %s)",
                (Config.DEFAULT_ADMIN_NAME, Config.DEFAULT_ADMIN_EMAIL, admin_hash),
            )
            admin_id = cursor.lastrowid
            print(f"Created default admin: {Config.DEFAULT_ADMIN_EMAIL}")
        else:
            admin_id = admin_row[0]
            print(f"Admin already exists: {Config.DEFAULT_ADMIN_EMAIL}")

        # Seed sample students if table is empty
        cursor.execute("SELECT COUNT(*) FROM students")
        if cursor.fetchone()[0] == 0:
            sample_students = [
                ("Aarav Sharma", "1MS22CS001", "aarav@college.edu", "Student@123", "CSE"),
                ("Priya Nair", "1MS22IS014", "priya@college.edu", "Student@123", "ISE"),
                ("Rohan Verma", "1MS22EC027", "rohan@college.edu", "Student@123", "ECE"),
                ("Sneha Patel", "1MS22AI009", "sneha@college.edu", "Student@123", "AI & ML"),
            ]
            for name, usn, email, raw_pw, dept in sample_students:
                cursor.execute(
                    """
                    INSERT INTO students (name, usn, email, password_hash, department)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (name, usn, email, generate_password_hash(raw_pw), dept),
                )
            print("Seeded 4 sample students (password: Student@123).")

        # Seed sample events if table is empty
        cursor.execute("SELECT COUNT(*) FROM events")
        if cursor.fetchone()[0] == 0:
            execute_sql_file(cursor, SEED_PATH)
            cursor.execute("UPDATE events SET created_by = %s WHERE created_by IS NULL", (admin_id,))
            print("Seeded 5 sample events.")

        # Seed sample registrations if table is empty
        cursor.execute("SELECT COUNT(*) FROM registrations")
        if cursor.fetchone()[0] == 0:
            cursor.execute("SELECT student_id FROM students ORDER BY student_id LIMIT 4")
            student_ids = [row[0] for row in cursor.fetchall()]
            cursor.execute("SELECT event_id FROM events ORDER BY event_id LIMIT 4")
            event_ids = [row[0] for row in cursor.fetchall()]

            sample_pairs = [
                (0, 0, "CONFIRMED"),
                (0, 1, "CONFIRMED"),
                (1, 0, "CONFIRMED"),
                (1, 2, "CONFIRMED"),
                (2, 1, "CONFIRMED"),
                (3, 0, "CONFIRMED"),
                (3, 3, "CANCELLED"),
            ]
            for s_idx, e_idx, status in sample_pairs:
                if s_idx < len(student_ids) and e_idx < len(event_ids):
                    cursor.execute(
                        """
                        INSERT INTO registrations (student_id, event_id, status, cancelled_at)
                        VALUES (%s, %s, %s, CASE WHEN %s = 'CANCELLED' THEN CURRENT_TIMESTAMP ELSE NULL END)
                        """,
                        (student_ids[s_idx], event_ids[e_idx], status, status),
                    )
            print("Seeded sample registrations.")

        conn.commit()
        print("Database initialization complete.")
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    init_database()
