-- ============================================================================
-- Event Student Reservation & Analytics System
-- Complete 3NF Relational Database Schema & Sample Dataset (MySQL 8.0)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS event_student_reservation_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE event_student_reservation_db;

-- Drop tables in reverse dependency order for clean re-runs
DROP VIEW IF EXISTS vw_department_participation;
DROP VIEW IF EXISTS vw_event_occupancy;
DROP TABLE IF EXISTS Registration;
DROP TABLE IF EXISTS Event;
DROP TABLE IF EXISTS Student;
DROP TABLE IF EXISTS Organizer;
DROP TABLE IF EXISTS Department;

-- ----------------------------------------------------------------------------
-- 1. Department Table
-- ----------------------------------------------------------------------------
CREATE TABLE Department (
    department_id INT AUTO_INCREMENT PRIMARY KEY,
    department_code VARCHAR(15) NOT NULL,
    department_name VARCHAR(120) NOT NULL,
    hod_name VARCHAR(100) NOT NULL,
    building VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_department_code UNIQUE (department_code),
    CONSTRAINT uq_department_name UNIQUE (department_name)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. Organizer Table
-- ----------------------------------------------------------------------------
CREATE TABLE Organizer (
    organizer_id INT AUTO_INCREMENT PRIMARY KEY,
    organizer_name VARCHAR(100) NOT NULL,
    organizer_type ENUM('Club', 'Department', 'Placement Cell', 'Admin') NOT NULL,
    email VARCHAR(150) NOT NULL,
    phone VARCHAR(15) NOT NULL,
    department_id INT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_organizer_email UNIQUE (email),
    CONSTRAINT chk_organizer_phone CHECK (CHAR_LENGTH(phone) >= 10),
    CONSTRAINT fk_organizer_department
        FOREIGN KEY (department_id) REFERENCES Department(department_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. Student Table
-- ----------------------------------------------------------------------------
CREATE TABLE Student (
    student_id INT AUTO_INCREMENT PRIMARY KEY,
    usn VARCHAR(20) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    semester INT NOT NULL,
    department_id INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_student_usn UNIQUE (usn),
    CONSTRAINT uq_student_email UNIQUE (email),
    CONSTRAINT chk_student_usn_len CHECK (CHAR_LENGTH(usn) >= 5),
    CONSTRAINT chk_student_semester CHECK (semester BETWEEN 1 AND 8),
    CONSTRAINT fk_student_department
        FOREIGN KEY (department_id) REFERENCES Department(department_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,
    INDEX idx_student_dept (department_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. Event Table
-- ----------------------------------------------------------------------------
CREATE TABLE Event (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    description TEXT NOT NULL,
    category ENUM('Technical', 'Workshop', 'Hackathon', 'Seminar', 'Cultural', 'Sports') NOT NULL,
    event_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    venue VARCHAR(150) NOT NULL,
    capacity INT NOT NULL,
    organizer_id INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_event_capacity CHECK (capacity > 0),
    CONSTRAINT chk_event_time_order CHECK (end_time > start_time),
    CONSTRAINT fk_event_organizer
        FOREIGN KEY (organizer_id) REFERENCES Organizer(organizer_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,
    INDEX idx_event_date (event_date),
    INDEX idx_event_category (category)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 5. Registration Table
-- ----------------------------------------------------------------------------
CREATE TABLE Registration (
    registration_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    event_id INT NOT NULL,
    status ENUM('Registered', 'Cancelled') NOT NULL DEFAULT 'Registered',
    registered_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancelled_at TIMESTAMP NULL DEFAULT NULL,
    CONSTRAINT uq_student_event UNIQUE (student_id, event_id),
    CONSTRAINT chk_registration_cancel_ts CHECK (
        (status = 'Registered' AND cancelled_at IS NULL)
        OR (status = 'Cancelled' AND cancelled_at IS NOT NULL)
    ),
    CONSTRAINT fk_registration_student
        FOREIGN KEY (student_id) REFERENCES Student(student_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_registration_event
        FOREIGN KEY (event_id) REFERENCES Event(event_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    INDEX idx_reg_event_status (event_id, status),
    INDEX idx_reg_student_status (student_id, status)
) ENGINE=InnoDB;

-- ============================================================================
-- Analytics Views
-- ============================================================================

CREATE VIEW vw_event_occupancy AS
SELECT
    e.event_id,
    e.title,
    e.category,
    e.event_date,
    e.venue,
    o.organizer_name,
    e.capacity,
    COUNT(CASE WHEN r.status = 'Registered' THEN 1 END) AS registered_count,
    COUNT(CASE WHEN r.status = 'Cancelled' THEN 1 END) AS cancelled_count,
    (e.capacity - COUNT(CASE WHEN r.status = 'Registered' THEN 1 END)) AS remaining_seats,
    ROUND((COUNT(CASE WHEN r.status = 'Registered' THEN 1 END) * 100.0) / e.capacity, 2) AS occupancy_percent
FROM Event e
INNER JOIN Organizer o ON e.organizer_id = o.organizer_id
LEFT JOIN Registration r ON e.event_id = r.event_id
GROUP BY e.event_id, e.title, e.category, e.event_date, e.venue, o.organizer_name, e.capacity;

CREATE VIEW vw_department_participation AS
SELECT
    d.department_id,
    d.department_code,
    d.department_name,
    COUNT(DISTINCT s.student_id) AS total_students,
    COUNT(CASE WHEN r.status = 'Registered' THEN 1 END) AS active_registrations,
    COUNT(CASE WHEN r.status = 'Cancelled' THEN 1 END) AS cancelled_registrations
FROM Department d
LEFT JOIN Student s ON d.department_id = s.department_id
LEFT JOIN Registration r ON s.student_id = r.student_id
GROUP BY d.department_id, d.department_code, d.department_name;

-- ============================================================================
-- Sample Data Insertion
-- ============================================================================

-- 1. Departments (6 departments)
INSERT INTO Department (department_code, department_name, hod_name, building) VALUES
('CSE', 'Computer Science and Engineering', 'Dr. Meera Kulkarni', 'CS & IT Block'),
('ISE', 'Information Science and Engineering', 'Dr. Rajeshwar Rao', 'CS & IT Block'),
('ECE', 'Electronics and Communication Engineering', 'Dr. Kavitha Iyer', 'Electronics Block'),
('AIML', 'Artificial Intelligence and Machine Learning', 'Dr. Arvind Hegde', 'Innovation Wing'),
('ME', 'Mechanical Engineering', 'Dr. Suresh Babu', 'Mechanical Block'),
('CE', 'Civil Engineering', 'Dr. Prakash Shetty', 'Civil Block');

-- 2. Organizers (4 organizers)
INSERT INTO Organizer (organizer_name, organizer_type, email, phone, department_id) VALUES
('ACM Student Chapter', 'Club', 'acm.club@college.edu', '9845011122', 1),
('IEEE Robotics Society', 'Club', 'ieee.robotics@college.edu', '9845022233', 3),
('Training & Placement Cell', 'Placement Cell', 'placement@college.edu', '9845033344', NULL),
('Cultural & Arts Committee', 'Admin', 'cultural@college.edu', '9845044455', NULL);

-- 3. Students (16 students)
INSERT INTO Student (usn, full_name, email, password_hash, semester, department_id) VALUES
('1WA25CS101', 'Aarav Sharma', 'aarav.sharma@college.edu', 'scrypt:32768:8:1$demo_hash_01', 5, 1),
('1WA25CS102', 'Yakub Khan', 'yakub.khan@college.edu', 'scrypt:32768:8:1$demo_hash_02', 5, 1),
('1WA25CS103', 'Diya Menon', 'diya.menon@college.edu', 'scrypt:32768:8:1$demo_hash_03', 3, 1),
('1WA25CS104', 'Karthik Bhat', 'karthik.bhat@college.edu', 'scrypt:32768:8:1$demo_hash_04', 7, 1),
('1WA25IS201', 'Priya Nair', 'priya.nair@college.edu', 'scrypt:32768:8:1$demo_hash_05', 5, 2),
('1WA25IS202', 'Siddharth Joshi', 'siddharth.joshi@college.edu', 'scrypt:32768:8:1$demo_hash_06', 3, 2),
('1WA25IS203', 'Ananya Deshmukh', 'ananya.deshmukh@college.edu', 'scrypt:32768:8:1$demo_hash_07', 7, 2),
('1WA25EC301', 'Rohan Verma', 'rohan.verma@college.edu', 'scrypt:32768:8:1$demo_hash_08', 5, 3),
('1WA25EC302', 'Neha Gowda', 'neha.gowda@college.edu', 'scrypt:32768:8:1$demo_hash_09', 3, 3),
('1WA25EC303', 'Vikram Aditya', 'vikram.aditya@college.edu', 'scrypt:32768:8:1$demo_hash_10', 7, 3),
('1WA25AI401', 'Sneha Patel', 'sneha.patel@college.edu', 'scrypt:32768:8:1$demo_hash_11', 5, 4),
('1WA25AI402', 'Arjun Reddy', 'arjun.reddy@college.edu', 'scrypt:32768:8:1$demo_hash_12', 3, 4),
('1WA25AI403', 'Ishita Roy', 'ishita.roy@college.edu', 'scrypt:32768:8:1$demo_hash_13', 5, 4),
('1WA25ME501', 'Manoj Kumar', 'manoj.kumar@college.edu', 'scrypt:32768:8:1$demo_hash_14', 6, 5),
('1WA25ME502', 'Pooja Hegde', 'pooja.hegde@college.edu', 'scrypt:32768:8:1$demo_hash_15', 4, 5),
('1WA25CE601', 'Nikhil Gowda', 'nikhil.gowda@college.edu', 'scrypt:32768:8:1$demo_hash_16', 6, 6);

-- 4. Events (10 events)
INSERT INTO Event (title, description, category, event_date, start_time, end_time, venue, capacity, organizer_id) VALUES
('AI & Machine Learning Workshop', 'Hands-on workshop on supervised learning and neural networks using Python.', 'Workshop', '2026-12-19', '10:00:00', '13:00:00', 'Seminar Hall A, CS Block', 60, 1),
('Database Design & SQL Tuning', 'Deep dive into 3NF normalization, indexing, and MySQL 8.0 query tuning.', 'Technical', '2026-12-22', '14:00:00', '17:00:00', 'Lab 302, CS & IT Block', 45, 1),
('Annual CodeSprint Hackathon', 'Inter-departmental coding hackathon solving real-world campus challenges.', 'Hackathon', '2026-12-26', '09:00:00', '18:00:00', 'Main Auditorium', 120, 1),
('Embedded Systems & IoT Bootcamp', 'Build sensor-driven IoT prototypes with microcontrollers and MQTT.', 'Workshop', '2026-12-28', '09:30:00', '12:30:00', 'Electronics Lab 2', 40, 2),
('Autonomous Robotics Challenge', 'Line-following and obstacle-avoidance bot competition.', 'Technical', '2027-01-04', '10:00:00', '16:00:00', 'Indoor Stadium', 50, 2),
('Career Readiness & Resume Clinic', 'Placement preparation session with alumni engineers and mock interviews.', 'Seminar', '2026-12-17', '11:00:00', '13:00:00', 'Placement Conference Room', 35, 3),
('Aptitude & DSA Interview Bootcamp', 'Targeted problem-solving strategies for technical campus placements.', 'Seminar', '2027-01-08', '14:00:00', '16:30:00', 'Seminar Hall B', 80, 3),
('Cultural Night: Rhythm & Beats', 'Evening of music, dance, and theatre performances by student clubs.', 'Cultural', '2027-01-12', '17:30:00', '21:00:00', 'Open Air Theatre', 250, 4),
('Photography & Short Film Fest', 'Campus-wide creative showcase and short film screening.', 'Cultural', '2027-01-15', '15:00:00', '18:30:00', 'Mini Auditorium', 90, 4),
('Inter-Department Cricket Cup', 'Knockout T10 cricket tournament across all engineering departments.', 'Sports', '2027-01-20', '08:30:00', '17:00:00', 'College Cricket Ground', 100, 4);

-- 5. Registrations (28 registrations: mix of Registered & Cancelled)
INSERT INTO Registration (student_id, event_id, status, registered_at, cancelled_at) VALUES
(1, 1, 'Registered', '2026-12-10 09:15:00', NULL),
(1, 2, 'Registered', '2026-12-10 09:20:00', NULL),
(1, 3, 'Registered', '2026-12-10 09:25:00', NULL),
(2, 1, 'Registered', '2026-12-10 10:00:00', NULL),
(2, 2, 'Registered', '2026-12-10 10:05:00', NULL),
(2, 6, 'Registered', '2026-12-10 10:12:00', NULL),
(3, 1, 'Cancelled',  '2026-12-10 11:00:00', '2026-12-11 14:30:00'),
(3, 8, 'Registered', '2026-12-10 11:15:00', NULL),
(4, 3, 'Registered', '2026-12-10 12:00:00', NULL),
(4, 7, 'Registered', '2026-12-10 12:10:00', NULL),
(5, 1, 'Registered', '2026-12-10 13:05:00', NULL),
(5, 2, 'Registered', '2026-12-10 13:10:00', NULL),
(6, 3, 'Cancelled',  '2026-12-10 14:00:00', '2026-12-11 16:00:00'),
(6, 6, 'Registered', '2026-12-10 14:20:00', NULL),
(7, 7, 'Registered', '2026-12-10 15:00:00', NULL),
(8, 4, 'Registered', '2026-12-11 09:30:00', NULL),
(8, 5, 'Registered', '2026-12-11 09:40:00', NULL),
(9, 4, 'Registered', '2026-12-11 10:15:00', NULL),
(9, 8, 'Registered', '2026-12-11 10:25:00', NULL),
(10, 5, 'Cancelled', '2026-12-11 11:00:00', '2026-12-12 08:45:00'),
(11, 1, 'Registered', '2026-12-11 11:30:00', NULL),
(11, 3, 'Registered', '2026-12-11 11:45:00', NULL),
(12, 1, 'Registered', '2026-12-11 12:15:00', NULL),
(13, 2, 'Registered', '2026-12-11 13:00:00', NULL),
(14, 10, 'Registered', '2026-12-11 14:10:00', NULL),
(15, 8, 'Registered', '2026-12-11 15:20:00', NULL),
(15, 9, 'Cancelled',  '2026-12-11 15:30:00', '2026-12-12 10:00:00'),
(16, 10, 'Registered', '2026-12-11 16:00:00', NULL);
