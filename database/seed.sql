-- ============================================================================
-- Sample Seed Data (Events) for Event Student Reservation & Analytics System
-- Note: For demo Admin and Student accounts with properly hashed passwords,
--       run: python database/init_db.py
-- ============================================================================

USE event_reservation_db;

INSERT INTO events (title, description, category, event_date, event_time, venue, capacity, created_by)
VALUES
    (
        'AI & Machine Learning Workshop',
        'Hands-on session covering supervised learning, neural networks, and model deployment with Python.',
        'Technical',
        DATE_ADD(CURDATE(), INTERVAL 7 DAY),
        '10:00:00',
        'Seminar Hall A, CS Block',
        60,
        NULL
    ),
    (
        'Annual CodeSprint Hackathon',
        '24-hour inter-departmental coding hackathon focused on solving real-world campus problems.',
        'Hackathon',
        DATE_ADD(CURDATE(), INTERVAL 14 DAY),
        '09:00:00',
        'Main Auditorium',
        120,
        NULL
    ),
    (
        'Database Design & SQL Tuning',
        'Deep dive into normalization, indexing strategies, and query optimization in MySQL 8.0.',
        'Workshop',
        DATE_ADD(CURDATE(), INTERVAL 10 DAY),
        '14:00:00',
        'Lab 302, IT Building',
        45,
        NULL
    ),
    (
        'Cultural Night: Rhythm & Beats',
        'An evening of music, dance, and drama performances by student clubs.',
        'Cultural',
        DATE_ADD(CURDATE(), INTERVAL 21 DAY),
        '17:30:00',
        'Open Air Theatre',
        200,
        NULL
    ),
    (
        'Career Readiness & Resume Clinic',
        'Interactive placement preparation talk with alumni engineers and mock interview tips.',
        'Seminar',
        DATE_ADD(CURDATE(), INTERVAL 5 DAY),
        '11:00:00',
        'Placement Cell Conference Room',
        30,
        NULL
    );
