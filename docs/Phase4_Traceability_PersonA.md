# Phase 4 – Traceability & SRS compliance review (Person A)

Legend: OK = implemented as written · SHARED = needs another member's part · P5 = scheduled for Phase 5

## FR-01 Login, Logout and Password Reset (UC-02, UC-03)
| SRS statement | Status | Where |
|---|---|---|
| Starts a server-side session, opens the role's home page | OK | `auth_controller.login`, Flask-Session (filesystem), `home_endpoint_for` |
| Five failed logins lock the account 15 min | OK | `User.register_failed_login`, config `MAX_FAILED_LOGINS/LOCK_MINUTES` |
| Error messages never reveal which field was wrong | OK | one generic message for unknown email / wrong password / locked / deactivated |
| Sessions expire after 30 idle minutes (NFR-02) | OK | `before_request` in `app/__init__.py` |
| One-hour, single-use reset link | OK | `User.issue_reset_token / find_by_reset_token / consume_reset_token` (only SHA-256 hash stored) |
| UC-03 2a unknown email -> same neutral message | OK | `forgot_password` |
| UC-03 3a expired/used link -> new link offered | OK | redirect to forgot-password with message |
| UC-03 postcondition: old sessions ended | OK | session fingerprint tied to password hash (`User.session_fingerprint`, checked in `current_user`) |
| UC-02 2c deactivated account refused | OK | `login` |
| Logout destroys the session | OK | `logout` (POST) |
| HTTPS / Secure + HttpOnly cookies in deployment | OK (config) | `SESSION_COOKIE_SECURE=1` in deployment; TLS itself is deployment (P5) |

## FR-02 Role-Based Access Control (UC-07)
| SRS statement | Status | Where |
|---|---|---|
| Every request checked on the server by role and ownership | OK | `roles_required`, `ensure_owner` |
| Not logged in -> redirect to login | OK | `login_required` |
| Denied -> 403 + audit entry | OK | `deny()` -> `ACCESS_DENIED` record |
| Administrators: account, course and audit functions | OK for course + audit (`/admin/audit`); account functions = FR-03 (not assigned to A) | |
| Students own attempts/results only; instructors own banks/quizzes/attempts | SHARED | helpers ready; B and C apply `ensure_owner` in their controllers |

## FR-04 Course and Enrollment Management (UC-06)
| SRS statement | Status | Where |
|---|---|---|
| Admin creates courses and assigns an instructor | OK | `course_controller.create_course` |
| Instructor enrolls/removes students singly or from a list of IDs | OK | `enroll` (comma/space/newline separated) |
| Unknown IDs reported and skipped | OK | `Course.enroll_by_university_ids` |
| Another instructor's course refused | OK | `ensure_owner` -> 403 |
| Removing a student keeps attempts | OK | `Course.remove_student` (tested) |
| Only enrolled students can start a course's quizzes | SHARED | dashboard lists only enrolled courses; C must also call `course.is_enrolled()` in `startAttempt` (see TEAM_GUIDE) |

## FR-10 Display of Available Quizzes (UC-13)
| SRS statement | Status | Where |
|---|---|---|
| Published quizzes of enrolled courses with window, duration | OK | `student_dashboard` + template |
| Server-computed status: Upcoming, Available, In progress, Completed, Closed, Attempt used | OK | `models/availability.py` |
| Start/Resume only if the server finds the student eligible | OK (hint) | `QuizStatus.can_start/can_resume`; final decision is C's transaction |
| Empty-state message | OK | template |
| Each student sees only their own quizzes | OK | tests |

## Other SRS items touched
| Item | Status |
|---|---|
| 2.7 FAQ page + in-app help per role | OK `/faq` |
| A-2 first administrator created at deployment | OK `flask create-admin` (demo admin only via `flask seed`) |
| NFR-02 30-min timeout | OK (test) |
| NFR-03 friendly errors, no stack traces | OK server side; "network lost" toast = client JS (C's countdown/autosave JS) |
| NFR-05 responsive | OK CSS + viewport; formal viewport test = P5 |
| Data Dictionary (`users`, `courses`, `enrollments`, ...) | OK all 13 tables, `failed_login_count` TINYINT on MySQL |

## Known differences from the documents (be ready to explain)
- Default DB is SQLite for development; MySQL = change `DATABASE_URL` (Design says MySQL).
- "Upcoming" quizzes are shown on the dashboard (Design wireframe 4.14) although FR-09 says quizzes appear at opening time.
- `/register` (student self-registration) comes from A-2 and the login wireframe, not from a numbered FR.
- SRS FR-10 cites "FR-18" for eligibility; the eligibility rule is FR-15/FR-16 (typo in the SRS).
