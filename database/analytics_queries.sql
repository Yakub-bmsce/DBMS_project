-- ============================================================================
-- DBMS Analytics Module - Comprehensive SQL Queries (MySQL 8.0)
-- Database: event_reservation_db
-- Demonstrates: SELECT, INSERT, UPDATE, DELETE, INNER JOIN, LEFT JOIN,
--   Multi-table JOIN, Subqueries, COUNT, SUM, AVG, MIN, MAX,
--   GROUP BY, HAVING, ORDER BY, and Database Views.
-- ============================================================================

USE event_reservation_db;

-- ----------------------------------------------------------------------------
-- VIEWS
-- ----------------------------------------------------------------------------

-- View 1: Event Registration Details (Multi-table INNER JOIN)
CREATE OR REPLACE VIEW vw_event_registration_details AS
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
    e.category,
    e.event_date,
    e.event_time,
    e.venue,
    e.capacity
FROM registrations r
INNER JOIN students s ON r.student_id = s.student_id
INNER JOIN events e ON r.event_id = e.event_id;

-- View 2: Event-Wise Registration Statistics (LEFT JOIN + Aggregates + GROUP BY)
CREATE OR REPLACE VIEW vw_event_analytics AS
SELECT
    e.event_id,
    e.title,
    e.category,
    e.event_date,
    e.event_time,
    e.venue,
    e.capacity,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_count,
    COUNT(CASE WHEN r.status = 'CANCELLED' THEN 1 END) AS cancelled_count,
    (e.capacity - COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END)) AS remaining_seats,
    ROUND(
        (COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) * 100.0) / e.capacity,
        2
    ) AS occupancy_percent
FROM events e
LEFT JOIN registrations r ON e.event_id = r.event_id
GROUP BY
    e.event_id, e.title, e.category, e.event_date, e.event_time, e.venue, e.capacity;

-- ----------------------------------------------------------------------------
-- 16 ANALYTICS & DML QUERIES
-- ----------------------------------------------------------------------------

-- Q1. Most popular events based on confirmed registration count (LEFT JOIN, GROUP BY, ORDER BY)
SELECT
    e.event_id,
    e.title,
    e.category,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS active_registrations
FROM events e
LEFT JOIN registrations r ON e.event_id = r.event_id
GROUP BY e.event_id, e.title, e.category
ORDER BY active_registrations DESC, e.title ASC;

-- Q2. Department-wise student participation (LEFT JOIN, COUNT, GROUP BY, ORDER BY)
SELECT
    s.department,
    COUNT(DISTINCT s.student_id) AS total_students,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_registrations,
    COUNT(CASE WHEN r.status = 'CANCELLED' THEN 1 END) AS cancelled_registrations
FROM students s
LEFT JOIN registrations r ON s.student_id = r.student_id
GROUP BY s.department
ORDER BY confirmed_registrations DESC, total_students DESC;

-- Q3. Events with zero active registrations (LEFT JOIN, GROUP BY, HAVING)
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

-- Q4. Events with confirmed registrations above average (Subquery + AVG + GROUP BY + HAVING)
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

-- Q5. Students registered for multiple events (INNER JOIN, GROUP BY, HAVING)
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

-- Q6. Available seats for each event using View (SELECT from VIEW + ORDER BY)
SELECT
    event_id,
    title,
    capacity,
    confirmed_count,
    remaining_seats,
    occupancy_percent
FROM vw_event_analytics
ORDER BY remaining_seats ASC;

-- Q7. Total registrations (confirmed + cancelled) per event (LEFT JOIN, COUNT, GROUP BY)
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

-- Q8. Total active registrations and overall capacity summary (COUNT, SUM, AVG, MIN, MAX)
SELECT
    COUNT(DISTINCT e.event_id) AS total_events,
    SUM(e.capacity) AS total_seat_capacity,
    MIN(e.capacity) AS min_event_capacity,
    MAX(e.capacity) AS max_event_capacity,
    ROUND(AVG(e.capacity), 2) AS avg_event_capacity,
    (SELECT COUNT(*) FROM registrations WHERE status = 'CONFIRMED') AS total_active_registrations
FROM events e;

-- Q9. Department with the highest participation (GROUP BY, ORDER BY, LIMIT)
SELECT
    s.department,
    COUNT(r.registration_id) AS active_registrations
FROM students s
INNER JOIN registrations r ON s.student_id = r.student_id
WHERE r.status = 'CONFIRMED'
GROUP BY s.department
ORDER BY active_registrations DESC
LIMIT 1;

-- Q10. Detailed student-event registration report (Multiple-table JOIN via View)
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

-- Q11. Category-wise event count and registration share (LEFT JOIN, COUNT, GROUP BY)
SELECT
    e.category,
    COUNT(DISTINCT e.event_id) AS total_events,
    COUNT(CASE WHEN r.status = 'CONFIRMED' THEN 1 END) AS confirmed_registrations
FROM events e
LEFT JOIN registrations r ON e.event_id = r.event_id
GROUP BY e.category
ORDER BY confirmed_registrations DESC;

-- Q12. Students who have not registered for any event yet (Subquery with NOT IN)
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

-- Q13. DML - INSERT a new sample event
INSERT INTO events (title, description, category, event_date, event_time, venue, capacity, created_by)
VALUES (
    'Cloud Native & Docker Lab',
    'Hands-on containerization workshop for beginners.',
    'Workshop',
    DATE_ADD(CURDATE(), INTERVAL 18 DAY),
    '10:30:00',
    'Cloud Lab 201',
    50,
    NULL
);

-- Q14. DML - UPDATE event capacity safely
UPDATE events
SET capacity = capacity + 10
WHERE title = 'Cloud Native & Docker Lab';

-- Q15. DML - DELETE the temporary sample event
DELETE FROM events
WHERE title = 'Cloud Native & Docker Lab';

-- Q16. Events with occupancy >= 50% (SELECT from VIEW + HAVING/WHERE)
SELECT
    event_id,
    title,
    confirmed_count,
    capacity,
    occupancy_percent
FROM vw_event_analytics
WHERE occupancy_percent >= 50.00
ORDER BY occupancy_percent DESC;
