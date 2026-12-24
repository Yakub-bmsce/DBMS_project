# ER Model & 3NF Normalization Documentation
**Project:** Event Student Reservation & Analytics System  
**Database Engine:** MySQL 8.0 (`InnoDB`, `utf8mb4`)  
**SQL Script:** [complete_3nf_database.sql](file:///c:/Users/Asus%20expertbook/OneDrive/Documents/DBMS-PRO/database/complete_3nf_database.sql)

---

## 1. Entity-Relationship (ER) Overview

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

### Cardinality & Referential Integrity Rules

| Relationship | Cardinality | Foreign Key | `ON DELETE` / `ON UPDATE` Behavior | Reason |
| :--- | :--- | :--- | :--- | :--- |
| `Department` → `Student` | **1 : N** (One department has many students) | `Student.department_id` → `Department.department_id` | `ON DELETE RESTRICT`, `ON UPDATE CASCADE` | Prevents accidentally deleting a department while students belong to it. |
| `Department` → `Organizer` | **1 : N** (Optional; institute-wide organizers have `NULL`) | `Organizer.department_id` → `Department.department_id` | `ON DELETE SET NULL`, `ON UPDATE CASCADE` | Organizers like Placement Cell or Cultural Committee are campus-wide (`NULL`). |
| `Organizer` → `Event` | **1 : N** (One organizer hosts many events) | `Event.organizer_id` → `Organizer.organizer_id` | `ON DELETE RESTRICT`, `ON UPDATE CASCADE` | Ensures every event always has a valid accountable organizer. |
| `Student` ↔ `Event` via `Registration` | **M : N** (Resolved into two **1 : N** relationships) | `Registration.student_id` → `Student.student_id`<br>`Registration.event_id` → `Event.event_id` | `ON DELETE CASCADE`, `ON UPDATE CASCADE` | Removing a student or event automatically cleans up its registration records. |

---

## 2. Constraints Summary

- **Primary Keys:** Surrogate `INT AUTO_INCREMENT` keys (`department_id`, `organizer_id`, `student_id`, `event_id`, `registration_id`) for compact indexing and stable foreign key references.
- **Uniqueness:**
  - `Student.usn` (`uq_student_usn`) & `Student.email` (`uq_student_email`)
  - `Organizer.email` (`uq_organizer_email`)
  - `Department.department_code` (`uq_department_code`) & `Department.department_name` (`uq_department_name`)
  - Composite unique key `Registration(student_id, event_id)` (`uq_student_event`) to prevent duplicate registrations for the same event.
- **Domain & Business Rule `CHECK` Constraints:**
  - `Student.semester BETWEEN 1 AND 8`
  - `CHAR_LENGTH(Student.usn) >= 5`
  - `CHAR_LENGTH(Organizer.phone) >= 10`
  - `Event.capacity > 0`
  - `Event.end_time > Event.start_time`
  - `Registration`: `cancelled_at` must be `NULL` when `status = 'Registered'` and non-`NULL` when `status = 'Cancelled'`.

---

## 3. Normalization Decisions (1NF → 2NF → 3NF)

### First Normal Form (1NF)
- Every table has a defined **Primary Key**.
- Every column holds **atomic values** (no comma-separated event lists in `Student`, no multi-valued phone/email lists).
- No repeating groups: student-event enrollments are stored as individual rows in `Registration`.

### Second Normal Form (2NF)
- All tables are in 1NF, and every non-key attribute depends on the **entire primary key** (no partial dependencies).
- In `Registration`, `status`, `registered_at`, and `cancelled_at` depend on the specific `(student_id, event_id)` / `registration_id` pairing—not on `student_id` alone or `event_id` alone.
- Student attributes (`full_name`, `email`) live in `Student`, and event attributes (`title`, `venue`, `capacity`) live in `Event`, avoiding duplication in `Registration`.

### Third Normal Form (3NF)
- No **transitive dependencies** (non-key attributes do not depend on other non-key attributes):
  1. **Department extraction:** If `department_name`, `hod_name`, and `building` were stored directly in `Student`, then `hod_name` and `building` would transitively depend on `department_code` (`student_id → department_code → hod_name, building`). Extracting `Department` removes this redundancy and update anomaly.
  2. **Organizer extraction:** If `organizer_name`, `organizer_type`, `email`, and `phone` were stored in `Event`, updating an organizer's phone or email would require updating multiple event rows. Extracting `Organizer` ensures `Event` only stores `organizer_id`.
  3. **Derived analytics not stored:** Seat counts (`registered_count`, `remaining_seats`, `occupancy_percent`) are computed dynamically via SQL views (`vw_event_occupancy`, `vw_department_participation`) rather than stored as redundant columns in `Event`, preventing stale counts.
