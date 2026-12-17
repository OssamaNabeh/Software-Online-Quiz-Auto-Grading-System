# Team guide – how B and C plug into the skeleton (written by A)

1. Branches: `feature/A-...`, `feature/B-...`, `feature/C-...`. Never delete branches after merging. One PR per feature to master.
2. Controllers: create your file in `src/app/controllers/` with a Blueprint named `bp` (names already registered in `controllers/__init__.py`):
   B -> `question_bank_controller.py`, `quiz_controller.py` · C -> `attempt_controller.py`, `grading_controller.py`. No edit to shared files needed.
3. Models: all 13 tables already exist with the exact Phase 3 columns. Add METHODS to your classes, do not rename/remove columns
   (B: models/quiz.py · C: models/attempt.py). If you must change a column, tell A first.
4. Security: use `@roles_required("INSTRUCTOR")`, `ensure_owner(owner_id)`, `log_audit(...)` from `utils/security.py`. Use `utils.clock.now()` as the only time source.
5. Templates: `{% extends "base.html" %}`, and put `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">` in every POST form (JS: header `X-CSRF-Token`).
6. Contract for C: the student dashboard posts to `POST /quizzes/<quiz_id>/start` (Start and Resume). `models/availability.quiz_status_for()` is only a display hint –
   AttemptController must re-check eligibility (Rules A/B) inside its own transaction.
7. Contract for B: the dashboard shows quizzes with `status == "PUBLISHED"` in courses the student is enrolled in; `Quiz.course` relationship exists.
8. Seed: `src/app/seed.py` has users/course/2 sample quizzes. B adds question seed there (or `seed_questions.py`).
9. Tests: `tests/conftest.py` has fixtures `client`, `world` (admin, inst, inst2, s1, s2, course) and `login()` – reuse them.
10. FR-04 rule for C: in `startAttempt`, check `course.is_enrolled(student_id)` on the server (the dashboard filter is not enough).
11. Password changes void old sessions automatically (`session_fingerprint`); nothing to do in your controllers.
