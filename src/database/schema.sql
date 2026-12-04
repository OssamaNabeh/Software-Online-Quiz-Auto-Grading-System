-- Online Quiz & Auto-Grading System (CSAI 203)
-- MySQL 8.0 Schema matching SDD Section 4.4.3

CREATE DATABASE IF NOT EXISTS online_quiz_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE online_quiz_db;

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('STUDENT', 'INSTRUCTOR', 'ADMIN') NOT NULL,
    account_status ENUM('ACTIVE', 'DEACTIVATED') NOT NULL DEFAULT 'ACTIVE',
    university_id VARCHAR(20) NULL UNIQUE,
    failed_login_count TINYINT NOT NULL DEFAULT 0,
    locked_until DATETIME NULL,
    reset_token_hash VARCHAR(255) NULL,
    reset_token_expires_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS courses (
    course_id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(20) NOT NULL,
    title VARCHAR(150) NOT NULL,
    term VARCHAR(30) NOT NULL,
    instructor_id INT NOT NULL,
    UNIQUE KEY uq_course_code_term (code, term),
    FOREIGN KEY (instructor_id) REFERENCES users(user_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS enrollments (
    course_id INT NOT NULL,
    student_id INT NOT NULL,
    enrolled_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (course_id, student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id),
    FOREIGN KEY (student_id) REFERENCES users(user_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS question_banks (
    bank_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    topic VARCHAR(100) NULL,
    instructor_id INT NOT NULL,
    is_archived BOOLEAN NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (instructor_id) REFERENCES users(user_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS questions (
    question_id INT AUTO_INCREMENT PRIMARY KEY,
    bank_id INT NOT NULL,
    copied_from_id INT NULL,
    text TEXT NOT NULL,
    type ENUM('SINGLE_CHOICE', 'MULTIPLE_SELECT', 'TRUE_FALSE') NOT NULL,
    options JSON NOT NULL,
    correct_answer JSON NOT NULL,
    points DECIMAL(6,2) NOT NULL DEFAULT 1.00,
    difficulty ENUM('EASY', 'MEDIUM', 'HARD') NOT NULL DEFAULT 'MEDIUM',
    topic VARCHAR(100) NULL,
    status ENUM('ACTIVE', 'ARCHIVED') NOT NULL DEFAULT 'ACTIVE',
    is_locked BOOLEAN NOT NULL DEFAULT 0,
    FOREIGN KEY (bank_id) REFERENCES question_banks(bank_id),
    FOREIGN KEY (copied_from_id) REFERENCES questions(question_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS quizzes (
    quiz_id INT AUTO_INCREMENT PRIMARY KEY,
    course_id INT NOT NULL,
    instructor_id INT NOT NULL,
    title VARCHAR(150) NOT NULL,
    description TEXT NULL,
    duration_minutes SMALLINT NOT NULL,
    opens_at DATETIME NOT NULL,
    closes_at DATETIME NOT NULL,
    status ENUM('DRAFT', 'PUBLISHED') NOT NULL DEFAULT 'DRAFT',
    shuffle_questions BOOLEAN NOT NULL DEFAULT 0,
    grade_policy ENUM('FIRST', 'LATEST', 'BEST') NOT NULL DEFAULT 'FIRST',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (course_id) REFERENCES courses(course_id),
    FOREIGN KEY (instructor_id) REFERENCES users(user_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS quiz_questions (
    quiz_question_id INT AUTO_INCREMENT PRIMARY KEY,
    quiz_id INT NOT NULL,
    question_id INT NOT NULL,
    position SMALLINT NOT NULL,
    points_override DECIMAL(6,2) NULL,
    UNIQUE KEY uq_quiz_question (quiz_id, question_id),
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id),
    FOREIGN KEY (question_id) REFERENCES questions(question_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS attempt_authorizations (
    authorization_id INT AUTO_INCREMENT PRIMARY KEY,
    quiz_id INT NOT NULL,
    student_id INT NOT NULL,
    instructor_id INT NOT NULL,
    reason VARCHAR(500) NOT NULL,
    granted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME NULL,
    status ENUM('UNUSED', 'USED', 'REVOKED') NOT NULL DEFAULT 'UNUSED',
    consumed_at DATETIME NULL,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id),
    FOREIGN KEY (student_id) REFERENCES users(user_id),
    FOREIGN KEY (instructor_id) REFERENCES users(user_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS quiz_attempts (
    attempt_id INT AUTO_INCREMENT PRIMARY KEY,
    quiz_id INT NOT NULL,
    student_id INT NOT NULL,
    authorization_id INT NULL UNIQUE,
    attempt_number SMALLINT NOT NULL,
    started_at DATETIME NOT NULL,
    deadline_at DATETIME NOT NULL,
    submitted_at DATETIME NULL,
    status ENUM('IN_PROGRESS', 'SUBMITTED', 'AUTO_SUBMITTED') NOT NULL DEFAULT 'IN_PROGRESS',
    UNIQUE KEY uq_student_quiz_attempt (student_id, quiz_id, attempt_number),
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id),
    FOREIGN KEY (student_id) REFERENCES users(user_id),
    FOREIGN KEY (authorization_id) REFERENCES attempt_authorizations(authorization_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS answers (
    answer_id INT AUTO_INCREMENT PRIMARY KEY,
    attempt_id INT NOT NULL,
    quiz_question_id INT NOT NULL,
    selected_options JSON NOT NULL,
    saved_at DATETIME NOT NULL,
    is_correct BOOLEAN NULL,
    awarded_points DECIMAL(6,2) NULL,
    UNIQUE KEY uq_attempt_question (attempt_id, quiz_question_id),
    FOREIGN KEY (attempt_id) REFERENCES quiz_attempts(attempt_id),
    FOREIGN KEY (quiz_question_id) REFERENCES quiz_questions(quiz_question_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS grades (
    grade_id INT AUTO_INCREMENT PRIMARY KEY,
    attempt_id INT NOT NULL UNIQUE,
    total_score DECIMAL(7,2) NOT NULL,
    max_score DECIMAL(7,2) NOT NULL,
    percentage DECIMAL(5,2) NOT NULL,
    finalized_at DATETIME NOT NULL,
    FOREIGN KEY (attempt_id) REFERENCES quiz_attempts(attempt_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS result_visibility_settings (
    setting_id INT AUTO_INCREMENT PRIMARY KEY,
    quiz_id INT NOT NULL,
    instructor_id INT NOT NULL,
    student_id INT NULL,
    state ENUM('HIDDEN', 'RELEASED') NOT NULL,
    released_at DATETIME NOT NULL,
    covers_grades_finalized_through DATETIME NOT NULL,
    show_answer_feedback BOOLEAN NOT NULL DEFAULT 0,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id),
    FOREIGN KEY (instructor_id) REFERENCES users(user_id),
    FOREIGN KEY (student_id) REFERENCES users(user_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_records (
    audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    actor_id INT NULL,
    action VARCHAR(60) NOT NULL,
    target_type VARCHAR(40) NOT NULL,
    target_id BIGINT NULL,
    occurred_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    details JSON NULL,
    FOREIGN KEY (actor_id) REFERENCES users(user_id)
) ENGINE=InnoDB;
