-- ============================================================================
-- Event Student Reservation & Analytics System
-- Verified DBMS Viva & Lab Submission SQL Queries (MySQL 8.0)
-- Target Database: event_reservation_db
-- ============================================================================

USE event_reservation_db;

-- ----------------------------------------------------------------------------
-- Query 1: Most Popular Events by Confirmed Registrations
-- Concepts: SELECT, LEFT JOIN, COUNT, CASE, GROUP BY, ORDER BY
-- Explanation: Lists every event (including those with 0 registrations) sorted
--              by active confirmed seat count in descending order.
-- ----------------------------------------------------------------------------
SELECT
    e.event_id,
    e.title,
    e.category,
    e.capacity,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_registrations
FROM events e
LEFT JOIN registrations r ON e.event_id = r.event_id
GROUP BY e.event_id, e.title, e.category, e.capacity
ORDER BY confirmed_registrations DESC, e.title ASC;

-- ----------------------------------------------------------------------------
-- Query 2: Department-Wise Student Participation
-- Concepts: LEFT JOIN, COUNT(DISTINCT), GROUP BY, ORDER BY
-- Explanation: Shows total registered students and their confirmed/cancelled
--              event registrations grouped by academic department.
-- ----------------------------------------------------------------------------
SELECT
    s.department,
    COUNT(DISTINCT s.student_id) AS total_students,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_registrations,
    COUNT(CASE WHEN r.status = 'CANCELLED' THEN 1 END) AS cancelled_registrations
FROM students s
LEFT JOIN registrations r ON s.student_id = r.student_id
GROUP BY s.department
ORDER BY confirmed_registrations DESC, total_students DESC;

-- ----------------------------------------------------------------------------
-- Query 3: Events With Zero Active Registrations
-- Concepts: LEFT JOIN, GROUP BY, HAVING, COUNT
-- Explanation: Finds upcoming or existing events that currently have no
--              confirmed student registrations so admins can promote them.
-- ----------------------------------------------------------------------------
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
ORDER BY e.event_date ASC;

-- ----------------------------------------------------------------------------
-- Query 4: Events With Registrations Above the Platform Average
-- Concepts: Nested Subquery, AVG, COUNT, GROUP BY, HAVING
-- Explanation: Compares each event's confirmed registration count against the
--              average confirmed count across all events.
-- ----------------------------------------------------------------------------
SELECT
    e.event_id,
    e.title,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_count
FROM events e
LEFT JOIN registrations r ON e.event_id = r.event_id
GROUP BY e.event_id, e.title
HAVING confirmed_count > (
    SELECT AVG(event_cnt)
    FROM (
        SELECT COUNT(CASE WHEN r2.status = 'CONFIRMED' THEN 1 END) AS event_cnt
        FROM events e2
        LEFT JOIN registrations r2 ON e2.event_id = r2.event_id
        GROUP BY e2.event_id
    ) AS event_totals
)
ORDER BY confirmed_count DESC;

-- ----------------------------------------------------------------------------
-- Query 5: Students Registered for Multiple Events
-- Concepts: INNER JOIN, WHERE, GROUP BY, HAVING, COUNT
-- Explanation: Identifies highly active students who hold more than one
--              confirmed event reservation.
-- ----------------------------------------------------------------------------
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
ORDER BY active_event_count DESC, s.name ASC;

-- ----------------------------------------------------------------------------
-- Query 6: Available Seats & Occupancy Percentage per Event (Using View)
-- Concepts: Database VIEW (vw_event_analytics), ORDER BY
-- Explanation: Queries the pre-defined analytics view to show capacity,
--              confirmed seats, remaining seats, and occupancy percentage.
-- ----------------------------------------------------------------------------
SELECT
    event_id,
    title,
    capacity,
    confirmed_count,
    remaining_seats,
    occupancy_percent
FROM vw_event_analytics
ORDER BY remaining_seats ASC;

-- ----------------------------------------------------------------------------
-- Query 7: Total Registrations (Confirmed + Cancelled) per Event
-- Concepts: LEFT JOIN, COUNT, GROUP BY, ORDER BY
-- Explanation: Summarizes total booking activity including cancellations
--              for each event.
-- ----------------------------------------------------------------------------
SELECT
    e.event_id,
    e.title,
    COUNT(r.registration_id) AS total_registrations,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_registrations,
    COUNT(CASE WHEN r.status = 'CANCELLED' THEN 1 END) AS cancelled_registrations
FROM events e
LEFT JOIN registrations r ON e.event_id = r.event_id
GROUP BY e.event_id, e.title
ORDER BY total_registrations DESC;

-- ----------------------------------------------------------------------------
-- Query 8: Overall Capacity & Active Registration Summary
-- Concepts: Aggregate Functions (COUNT, SUM, MIN, MAX, AVG), Scalar Subquery
-- Explanation: Produces platform-wide KPIs for event seat capacity and total
--              active registrations.
-- ----------------------------------------------------------------------------
SELECT
    COUNT(DISTINCT e.event_id) AS total_events,
    SUM(e.capacity) AS total_seat_capacity,
    MIN(e.capacity) AS min_event_capacity,
    MAX(e.capacity) AS max_event_capacity,
    ROUND(AVG(e.capacity), 2) AS avg_event_capacity,
    (SELECT COUNT(*) FROM registrations WHERE status = 'CONFIRMED') AS total_active_registrations
FROM events e;

-- ----------------------------------------------------------------------------
-- Query 9: Department With the Highest Participation
-- Concepts: INNER JOIN, GROUP BY, ORDER BY, LIMIT
-- Explanation: Ranks departments by confirmed registrations and returns the
--              single most active department.
-- ----------------------------------------------------------------------------
SELECT
    s.department,
    COUNT(r.registration_id) AS active_registrations
FROM students s
INNER JOIN registrations r ON s.student_id = r.student_id
WHERE r.status = 'CONFIRMED'
GROUP BY s.department
ORDER BY active_registrations DESC
LIMIT 1;

-- ----------------------------------------------------------------------------
-- Query 10: Complete Student-Event Registration Details (Multi-Table View)
-- Concepts: Multi-table INNER JOIN via VIEW (vw_event_registration_details)
-- Explanation: Combines registrations, students, and events into a single
--              audit trail ordered by most recent registration.
-- ----------------------------------------------------------------------------
SELECT
    registration_id,
    student_name,
    usn,
    department,
    event_title,
    category,
    event_date,
    status,
    registered_at
FROM vw_event_registration_details
ORDER BY registered_at DESC;

-- ----------------------------------------------------------------------------
-- Query 11: Category-Wise Event Count & Participation
-- Concepts: LEFT JOIN, COUNT(DISTINCT), GROUP BY, ORDER BY
-- Explanation: Measures which event categories (Technical, Workshop, etc.)
--              attract the most student registrations.
-- ----------------------------------------------------------------------------
SELECT
    e.category,
    COUNT(DISTINCT e.event_id) AS total_events,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_registrations
FROM events e
LEFT JOIN registrations r ON e.event_id = r.event_id
GROUP BY e.category
ORDER BY confirmed_registrations DESC;

-- ----------------------------------------------------------------------------
-- Query 12: Students With No Active Event Registrations
-- Concepts: Subquery with NOT IN, ORDER BY
-- Explanation: Lists students who have signed up on the platform but do not
--              currently hold any confirmed event registration.
-- ----------------------------------------------------------------------------
SELECT
    s.student_id,
    s.usn,
    s.name,
    s.department
FROM students s
WHERE s.student_id NOT IN (
    SELECT DISTINCT student_id
    FROM registrations
    WHERE status = 'CONFIRMED'
)
ORDER BY s.name ASC;

-- ----------------------------------------------------------------------------
-- Query 13: Event With Maximum Confirmed Registrations
-- Concepts: Subquery with MAX, GROUP BY, HAVING
-- Explanation: Finds the event(s) achieving the highest confirmed turnout.
-- ----------------------------------------------------------------------------
SELECT
    e.event_id,
    e.title,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_count
FROM events e
LEFT JOIN registrations r ON e.event_id = r.event_id
GROUP BY e.event_id, e.title
HAVING confirmed_count = (
    SELECT MAX(cnt)
    FROM (
        SELECT COUNT(CASE WHEN r2.status = 'CONFIRMED' THEN 1 END) AS cnt
        FROM events e2
        LEFT JOIN registrations r2 ON e2.event_id = r2.event_id
        GROUP BY e2.event_id
    ) AS counts
);

-- ----------------------------------------------------------------------------
-- Query 14: DML — INSERT a New Event
-- Concepts: INSERT INTO
-- Explanation: Demonstrates inserting a new event record into the events table.
-- ----------------------------------------------------------------------------
INSERT INTO events (title, description, category, event_date, event_time, venue, capacity, created_by)
VALUES (
    'DBMS Viva Demo Seminar',
    'Temporary demonstration event for SQL INSERT/UPDATE/DELETE verification.',
    'Seminar',
    DATE_ADD(CURDATE(), INTERVAL 30 DAY),
    '11:00:00',
    'Seminar Hall C',
    40,
    NULL
);

-- ----------------------------------------------------------------------------
-- Query 15: DML — UPDATE Event Capacity
-- Concepts: UPDATE, WHERE
-- Explanation: Demonstrates updating the seat capacity of an existing event.
-- ----------------------------------------------------------------------------
UPDATE events
SET capacity = capacity + 15
WHERE title = 'DBMS Viva Demo Seminar';

-- ----------------------------------------------------------------------------
-- Query 16: DML — DELETE the Temporary Event
-- Concepts: DELETE FROM, WHERE
-- Explanation: Demonstrates safe removal of the temporary event record.
-- ----------------------------------------------------------------------------
DELETE FROM events
WHERE title = 'DBMS Viva Demo Seminar';
