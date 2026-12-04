-- SQLite-compatible mirror of schema.sql for zero-setup local dev & pytest

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('STUDENT', 'INSTRUCTOR', 'ADMIN')),
    account_status TEXT NOT NULL DEFAULT 'ACTIVE',
    university_id TEXT NULL UNIQUE,
    failed_login_count INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT NULL,
    reset_token_hash TEXT NULL,
    reset_token_expires_at TEXT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS courses (
    course_id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    term TEXT NOT NULL,
    instructor_id INTEGER NOT NULL,
    UNIQUE (code, term),
    FOREIGN KEY (instructor_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS enrollments (
    course_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    enrolled_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (course_id, student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id),
    FOREIGN KEY (student_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS question_banks (
    bank_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    topic TEXT NULL,
    instructor_id INTEGER NOT NULL,
    is_archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (instructor_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS questions (
    question_id INTEGER PRIMARY KEY AUTOINCREMENT,
    bank_id INTEGER NOT NULL,
    copied_from_id INTEGER NULL,
    text TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('SINGLE_CHOICE', 'MULTIPLE_SELECT', 'TRUE_FALSE')),
    options TEXT NOT NULL,
    correct_answer TEXT NOT NULL,
    points REAL NOT NULL DEFAULT 1.00,
    difficulty TEXT NOT NULL DEFAULT 'MEDIUM',
    topic TEXT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    is_locked INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (bank_id) REFERENCES question_banks(bank_id),
    FOREIGN KEY (copied_from_id) REFERENCES questions(question_id)
);

CREATE TABLE IF NOT EXISTS quizzes (
    quiz_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL,
    instructor_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT NULL,
    duration_minutes INTEGER NOT NULL,
    opens_at TEXT NOT NULL,
    closes_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    shuffle_questions INTEGER NOT NULL DEFAULT 0,
    grade_policy TEXT NOT NULL DEFAULT 'FIRST',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (course_id) REFERENCES courses(course_id),
    FOREIGN KEY (instructor_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS quiz_questions (
    quiz_question_id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    position INTEGER NOT NULL,
    points_override REAL NULL,
    UNIQUE (quiz_id, question_id),
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id),
    FOREIGN KEY (question_id) REFERENCES questions(question_id)
);

CREATE TABLE IF NOT EXISTS attempt_authorizations (
    authorization_id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    instructor_id INTEGER NOT NULL,
    reason TEXT NOT NULL,
    granted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT NULL,
    status TEXT NOT NULL DEFAULT 'UNUSED',
    consumed_at TEXT NULL,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id),
    FOREIGN KEY (student_id) REFERENCES users(user_id),
    FOREIGN KEY (instructor_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    authorization_id INTEGER NULL UNIQUE,
    attempt_number INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    deadline_at TEXT NOT NULL,
    submitted_at TEXT NULL,
    status TEXT NOT NULL DEFAULT 'IN_PROGRESS',
    UNIQUE (student_id, quiz_id, attempt_number),
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id),
    FOREIGN KEY (student_id) REFERENCES users(user_id),
    FOREIGN KEY (authorization_id) REFERENCES attempt_authorizations(authorization_id)
);

CREATE TABLE IF NOT EXISTS answers (
    answer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL,
    quiz_question_id INTEGER NOT NULL,
    selected_options TEXT NOT NULL,
    saved_at TEXT NOT NULL,
    is_correct INTEGER NULL,
    awarded_points REAL NULL,
    UNIQUE (attempt_id, quiz_question_id),
    FOREIGN KEY (attempt_id) REFERENCES quiz_attempts(attempt_id),
    FOREIGN KEY (quiz_question_id) REFERENCES quiz_questions(quiz_question_id)
);

CREATE TABLE IF NOT EXISTS grades (
    grade_id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL UNIQUE,
    total_score REAL NOT NULL,
    max_score REAL NOT NULL,
    percentage REAL NOT NULL,
    finalized_at TEXT NOT NULL,
    FOREIGN KEY (attempt_id) REFERENCES quiz_attempts(attempt_id)
);

CREATE TABLE IF NOT EXISTS result_visibility_settings (
    setting_id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    instructor_id INTEGER NOT NULL,
    student_id INTEGER NULL,
    state TEXT NOT NULL CHECK (state IN ('HIDDEN', 'RELEASED')),
    released_at TEXT NOT NULL,
    covers_grades_finalized_through TEXT NOT NULL,
    show_answer_feedback INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id),
    FOREIGN KEY (instructor_id) REFERENCES users(user_id),
    FOREIGN KEY (student_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS audit_records (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id INTEGER NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id INTEGER NULL,
    occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    details TEXT NULL,
    FOREIGN KEY (actor_id) REFERENCES users(user_id)
);
