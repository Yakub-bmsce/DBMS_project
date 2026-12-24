-- ============================================================================
-- Event Student Reservation & Analytics System
-- MySQL 8.0 Database Schema
-- ============================================================================

CREATE DATABASE IF NOT EXISTS event_reservation_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE event_reservation_db;

-- ----------------------------------------------------------------------------
-- 1. Admins Table
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admins (
    admin_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. Students Table
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS students (
    student_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    usn VARCHAR(20) NOT NULL UNIQUE,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    department VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_students_department (department)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. Events Table
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS events (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    description TEXT NOT NULL,
    category VARCHAR(60) NOT NULL DEFAULT 'General',
    event_date DATE NOT NULL,
    event_time TIME NOT NULL,
    venue VARCHAR(150) NOT NULL,
    registration_deadline DATE NULL,
    capacity INT NOT NULL,
    created_by INT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_events_capacity CHECK (capacity > 0),
    CONSTRAINT fk_events_admin
        FOREIGN KEY (created_by) REFERENCES admins(admin_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,
    INDEX idx_events_date (event_date),
    INDEX idx_events_category (category)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. Registrations Table
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS registrations (
    registration_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    event_id INT NOT NULL,
    status ENUM('CONFIRMED', 'CANCELLED') NOT NULL DEFAULT 'CONFIRMED',
    registered_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancelled_at TIMESTAMP NULL DEFAULT NULL,
    CONSTRAINT uq_student_event UNIQUE (student_id, event_id),
    CONSTRAINT fk_reg_student
        FOREIGN KEY (student_id) REFERENCES students(student_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_reg_event
        FOREIGN KEY (event_id) REFERENCES events(event_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    INDEX idx_reg_event_status (event_id, status),
    INDEX idx_reg_student_status (student_id, status)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4b. Password Reset OTPs Table
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS password_reset_otps (
    otp_id INT AUTO_INCREMENT PRIMARY KEY,
    role ENUM('student', 'admin') NOT NULL,
    email VARCHAR(150) NOT NULL,
    otp_code VARCHAR(10) NOT NULL,
    expires_at DATETIME NOT NULL,
    is_used BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_otp_lookup (role, email, is_used)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 5. Analytics Views (Event Registration Details & Event-Wise Statistics)
-- ----------------------------------------------------------------------------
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

CREATE OR REPLACE VIEW vw_event_analytics AS
SELECT
    e.event_id,
    e.title,
    e.category,
    e.event_date,
    e.event_time,
    e.venue,
    e.registration_deadline,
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
    e.event_id,
    e.title,
    e.category,
    e.event_date,
    e.event_time,
    e.venue,
    e.registration_deadline,
    e.capacity;
