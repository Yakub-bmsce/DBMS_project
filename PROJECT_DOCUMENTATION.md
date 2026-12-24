# Event Student Reservation & Analytics System — Project Documentation

---

## 1. Project Abstract

The **Event Student Reservation & Analytics System** (`CampusEvents`) is a full-stack Database Management System (DBMS) web application designed for colleges and universities to streamline campus event management, student seat reservations, and participation analytics. Built with **HTML, CSS, JavaScript**, **Python Flask**, and **MySQL 8.0**, the platform enforces strict relational integrity, salted password hashing, transactional seat-capacity locking, and duplicate-registration prevention while providing administrators with real-time SQL-driven charts and occupancy insights.

---

## 2. Problem Statement

In many colleges, event registrations are managed through ad-hoc spreadsheets or generic forms, leading to:
- **Overbooking:** Seat limits are exceeded because capacity is not checked atomically.
- **Duplicate Entries:** Students accidentally submit multiple registrations for the same event.
- **Poor Visibility:** Students lack a single portal to track or cancel their reservations, and administrators cannot easily measure department-wise participation, event popularity, or seat occupancy.

---

## 3. Objectives

1. Provide a secure role-based portal for **Students** and **Administrators**.
2. Enforce **MySQL 8.0** relational constraints (`PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, `CHECK`) and **3NF normalization**.
3. Prevent **duplicate registrations** and **over-capacity bookings** using database constraints and row-level transactions (`SELECT ... FOR UPDATE`).
4. Protect user credentials using **Werkzeug salted password hashing** and HTTP-only session cookies.
5. Deliver a live **Admin Analytics Dashboard** powered by SQL joins, subqueries, aggregate functions, `GROUP BY`, `HAVING`, and database views.

---

## 4. Software and Hardware Requirements

### Software Requirements
- **Operating System:** Windows 10/11, macOS, or Linux
- **Backend Runtime:** Python 3.10+ (tested on Python 3.13.7)
- **Web Framework:** Flask 3.1.0, Werkzeug 3.1.3, python-dotenv 1.0.1
- **Database:** MySQL 8.0 Server & MySQL Workbench 8.0
- **DB Driver:** `mysql-connector-python` 9.1.0
- **Frontend:** HTML5, CSS3, ES6 JavaScript, Chart.js 4.4.7
- **IDE / Browser:** Visual Studio Code, Chrome / Edge / Firefox

### Hardware Requirements
- **Processor:** Dual-core 2.0 GHz or higher
- **RAM:** Minimum 4 GB (8 GB recommended)
- **Storage:** 500 MB free disk space

---

## 5. ER Diagram

The complete 3NF database model (defined in [complete_3nf_database.sql](file:///c:/Users/Asus%20expertbook/OneDrive/Documents/DBMS-PRO/database/complete_3nf_database.sql) and [ER_AND_NORMALIZATION.md](file:///c:/Users/Asus%20expertbook/OneDrive/Documents/DBMS-PRO/database/ER_AND_NORMALIZATION.md)) consists of five core entities:

```mermaid
erDiagram
    Department ||--o{ Student : "enrolls"
    Department ||--o{ Organizer : "hosts (optional)"
    Organizer ||--o{ Event : "organizes"
    Student ||--o{ Registration : "submits"
    Event ||--o{ Registration : "receives"

    Department {
        int department_id PK
        varchar department_code UK
        varchar department_name UK
        varchar hod_name
        varchar building
    }
    Organizer {
        int organizer_id PK
        varchar organizer_name
        enum organizer_type
        varchar email UK
        varchar phone
        int department_id FK
    }
    Student {
        int student_id PK
        varchar usn UK
        varchar full_name
        varchar email UK
        varchar password_hash
        int semester
        int department_id FK
    }
    Event {
        int event_id PK
        varchar title
        text description
        enum category
        date event_date
        time start_time
        time end_time
        varchar venue
        int capacity
        int organizer_id FK
    }
    Registration {
        int registration_id PK
        int student_id FK
        int event_id FK
        enum status
        timestamp registered_at
        timestamp cancelled_at
    }
```

---

## 6. Relational Schema

- **Department**(`department_id` PK, `department_code` UK, `department_name` UK, `hod_name`, `building`, `created_at`)
- **Organizer**(`organizer_id` PK, `organizer_name`, `organizer_type`, `email` UK, `phone`, `department_id` FK → `Department.department_id`, `created_at`)
- **Student**(`student_id` PK, `usn` UK, `full_name`, `email` UK, `password_hash`, `semester`, `department_id` FK → `Department.department_id`, `created_at`)
- **Event**(`event_id` PK, `title`, `description`, `category`, `event_date`, `start_time`, `end_time`, `venue`, `capacity`, `organizer_id` FK → `Organizer.organizer_id`, `created_at`)
- **Registration**(`registration_id` PK, `student_id` FK → `Student.student_id`, `event_id` FK → `Event.event_id`, `status`, `registered_at`, `cancelled_at`, `UNIQUE(student_id, event_id)`)

*(Note: The live Flask application in [schema.sql](file:///c:/Users/Asus%20expertbook/OneDrive/Documents/DBMS-PRO/database/schema.sql) uses `admins`, `students`, `events`, and `registrations` for streamlined student signup and admin authentication.)*

---

## 7. Normalization up to 3NF

1. **1NF (First Normal Form):** Every table has an explicit primary key and atomic attributes; no repeating groups or comma-separated lists exist.
2. **2NF (Second Normal Form):** All non-key attributes depend on the full primary key. `Registration` only stores `status`, `registered_at`, and `cancelled_at`, while student and event details remain in `Student` and `Event`.
3. **3NF (Third Normal Form):** All transitive dependencies are eliminated:
   - `hod_name` and `building` depend on `department_id`, not `student_id`, so `Department` is a separate table.
   - `organizer_name`, `email`, and `phone` depend on `organizer_id`, not `event_id`, so `Organizer` is a separate table.
   - Derived metrics (`remaining_seats`, `occupancy_percent`) are computed via SQL views rather than stored redundantly.

---

## 8. Database Table Descriptions

| Table | Purpose | Key Constraints |
| :--- | :--- | :--- |
| `Department` | Stores academic departments | `PK(department_id)`, `UNIQUE(department_code, department_name)` |
| `Organizer` | Stores clubs, cells, and departments hosting events | `PK(organizer_id)`, `UNIQUE(email)`, `CHECK(CHAR_LENGTH(phone) >= 10)`, `FK(department_id)` |
| `Student` | Stores registered students & hashed passwords | `PK(student_id)`, `UNIQUE(usn, email)`, `CHECK(semester BETWEEN 1 AND 8)`, `FK(department_id)` |
| `Event` | Stores scheduled campus events & seat capacity | `PK(event_id)`, `CHECK(capacity > 0)`, `CHECK(end_time > start_time)`, `FK(organizer_id)` |
| `Registration` | Resolves M:N relationship between `Student` and `Event` | `PK(registration_id)`, `UNIQUE(student_id, event_id)`, `FK(student_id, event_id)` |

---

## 9. Important SQL Queries with Explanations

All 16 queries and views are saved in [analytics_queries.sql](file:///c:/Users/Asus%20expertbook/OneDrive/Documents/DBMS-PRO/database/analytics_queries.sql). Key examples:

1. **Event-Wise Registration Statistics (View + `LEFT JOIN` + `COUNT` + `GROUP BY`):**
   ```sql
   SELECT event_id, title, capacity, confirmed_count, remaining_seats, occupancy_percent
   FROM vw_event_analytics
   ORDER BY remaining_seats ASC;
   ```
   Computes live seat availability and occupancy percentage for every event.

2. **Events With Registrations Above Average (Subquery + `AVG` + `HAVING`):**
   ```sql
   SELECT e.event_id, e.title, COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_count
   FROM events e
   LEFT JOIN registrations r ON e.event_id = r.event_id
   GROUP BY e.event_id, e.title
   HAVING confirmed_count > (
       SELECT AVG(event_cnt) FROM (
           SELECT COUNT(CASE WHEN r2.status = 'CONFIRMED' THEN 1 END) AS event_cnt
           FROM events e2 LEFT JOIN registrations r2 ON e2.event_id = r2.event_id
           GROUP BY e2.event_id
       ) AS event_totals
   );
   ```

3. **Events With Zero Registrations (`LEFT JOIN` + `HAVING`):**
   ```sql
   SELECT e.event_id, e.title, e.category, e.event_date
   FROM events e
   LEFT JOIN registrations r ON e.event_id = r.event_id AND r.status = 'CONFIRMED'
   GROUP BY e.event_id, e.title, e.category, e.event_date
   HAVING COUNT(r.registration_id) = 0;
   ```

4. **Students Registered for Multiple Events (`INNER JOIN` + `GROUP BY` + `HAVING`):**
   ```sql
   SELECT s.usn, s.name, s.department, COUNT(r.registration_id) AS active_event_count
   FROM students s
   INNER JOIN registrations r ON s.student_id = r.student_id
   WHERE r.status = 'CONFIRMED'
   GROUP BY s.student_id, s.usn, s.name, s.department
   HAVING COUNT(r.registration_id) > 1;
   ```

5. **Department With Highest Participation (`INNER JOIN` + `GROUP BY` + `ORDER BY` + `LIMIT`):**
   ```sql
   SELECT s.department, COUNT(r.registration_id) AS active_registrations
   FROM students s
   INNER JOIN registrations r ON s.student_id = r.student_id
   WHERE r.status = 'CONFIRMED'
   GROUP BY s.department
   ORDER BY active_registrations DESC
   LIMIT 1;
   ```

---

## 10. Screenshots Section

Include screenshots of the running application here for final submission:
1. **Student Login & Signup Pages** (`/student/login`, `/student/signup`)
2. **Student Dashboard — Available Events & Seat Counts** (`/student/dashboard`)
3. **Student Dashboard — My Registrations & Cancellation**
4. **Admin Login Page** (`/admin/login`)
5. **Admin Dashboard — Analytics Charts, KPI Cards & DBMS Insights** (`/admin/dashboard`)
6. **Admin Dashboard — Add/Edit Event Modal & CSV Upload**
7. **MySQL Workbench — Schema Tables & `vw_event_analytics` Output**

---

## 11. Conclusion

The **Event Student Reservation & Analytics System** successfully demonstrates how a properly normalized relational database in **MySQL 8.0** integrates with a **Python Flask** backend and responsive **HTML/CSS/JS** frontend. By combining database-level constraints, row-level locking, salted password hashing, and SQL-powered analytics, the system eliminates manual registration errors and gives college administrators actionable participation insights.

---

## How to Run Locally (VS Code, Python Flask & MySQL 8.0)

1. **Open the Project in VS Code:**
   - Open the `DBMS-PRO` folder in VS Code and open the integrated PowerShell terminal.
2. **Create & Activate Virtual Environment:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. **Configure `.env`:**
   ```powershell
   copy .env.example .env
   ```
   Set `DB_USER=root` and `DB_PASSWORD=<your_mysql_password>` in `.env`.
4. **Initialize MySQL 8.0 Database:**
   ```powershell
   python database/init_db.py
   ```
   *(Optional: To load the standalone 5-table 3NF dataset in MySQL Workbench, execute [complete_3nf_database.sql](file:///c:/Users/Asus%20expertbook/OneDrive/Documents/DBMS-PRO/database/complete_3nf_database.sql).)*
5. **Run Tests & Start the Server:**
   ```powershell
   python -m unittest discover -s tests -v
   python app.py
   ```
6. **Open in Browser:**
   - Student Portal: `http://localhost:5000`
   - Admin Portal: `http://localhost:5000/admin/login` (`admin@college.edu` / `Admin@123`)
