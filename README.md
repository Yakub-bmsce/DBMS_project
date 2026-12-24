# Event Student Reservation & Analytics System

A full-stack college event reservation and participation analytics platform built with **HTML, CSS, JavaScript**, **Python Flask**, and **MySQL 8.0**.

---

## Folder Structure

```text
DBMS-PRO/
├── app.py                      # Flask routes (pages + REST APIs)
├── config.py                   # Environment configuration
├── requirements.txt            # Python dependencies
├── .env.example                # Sample environment variables
├── README.md                   # Project documentation
├── database/
│   ├── schema.sql              # MySQL 8.0 DDL (tables, constraints, view)
│   ├── seed.sql                # Sample events SQL
│   ├── init_db.py              # One-command schema + hashed demo data initializer
│   └── db.py                   # MySQL connection pool & cursor helper
├── utils/
│   ├── auth.py                 # Password hashing (Werkzeug) & role decorators
│   └── validators.py           # Input validation helpers
├── templates/
│   ├── base.html               # Shared layout & navbar
│   ├── index.html              # Public landing & upcoming events
│   ├── student_signup.html     # Student registration
│   ├── student_login.html      # Student login
│   ├── student_dashboard.html  # Browse/reserve events & manage registrations
│   ├── admin_login.html        # Admin login
│   └── admin_dashboard.html    # Event CRUD, student/reg tables & analytics
├── static/
│   ├── css/style.css           # Responsive UI styles
│   └── js/
│       ├── main.js             # Fetch helper, toast alerts, tabs
│       ├── student.js          # Student dashboard logic
│       └── admin.js            # Admin dashboard & analytics logic
└── tests/
    └── test_app.py             # Unit tests for validation, auth & routes
```

---

## Database Design (MySQL 8.0)

The schema in `database/schema.sql` uses **InnoDB** with `utf8mb4` and enforces relational integrity:

1. **`admins`**: `admin_id` (PK), `name`, `email` (UNIQUE), `password_hash`, `created_at`
2. **`students`**: `student_id` (PK), `name`, `usn` (UNIQUE), `email` (UNIQUE), `password_hash`, `department` (indexed), `created_at`
3. **`events`**: `event_id` (PK), `title`, `description`, `category` (indexed), `event_date` (indexed), `event_time`, `venue`, `capacity` (`CHECK (capacity > 0)`), `created_by` (FK -> `admins.admin_id`, `ON DELETE SET NULL`), `created_at`, `updated_at`
4. **`registrations`**: `registration_id` (PK), `student_id` (FK -> `students.student_id`, `ON DELETE CASCADE`), `event_id` (FK -> `events.event_id`, `ON DELETE CASCADE`), `status` (`ENUM('CONFIRMED', 'CANCELLED')`), `registered_at`, `cancelled_at`, and `UNIQUE KEY uq_student_event (student_id, event_id)`
5. **`vw_event_analytics`** (SQL View): Aggregates `confirmed_count`, `cancelled_count`, `remaining_seats`, and `occupancy_percent` per event.

### Concurrency & Integrity Guarantees
- **No plain-text passwords**: All passwords are hashed with `werkzeug.security.generate_password_hash` and verified with `check_password_hash`.
- **Duplicate prevention**: Enforced both at the application level and via `UNIQUE (student_id, event_id)`.
- **Capacity enforcement**: Event registration uses a MySQL transaction with `SELECT ... FOR UPDATE` on the event row so concurrent requests cannot exceed `capacity`.

---

## Setup Instructions

### 1. Create a Virtual Environment & Install Dependencies
```bash
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and update your MySQL 8.0 credentials:
```bash
copy .env.example .env
```

### 3. Initialize the MySQL 8.0 Database
Make sure MySQL 8.0 Server is running, then run:
```bash
python database/init_db.py
```
This creates `event_reservation_db`, applies `database/schema.sql`, and seeds:
- **Admin**: `admin@college.edu` / `Admin@123` (or values from `.env`)
- **Sample Students**: e.g. `aarav@college.edu` / `Student@123`
- **Sample Events & Registrations**

### 4. Run the Application
```bash
python app.py
```
Open `http://localhost:5000` in your browser.

---

## Running Unit Tests
```bash
python -m unittest discover -s tests -v
```
