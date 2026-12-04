"""
Integration Tests for FR-11, FR-12, FR-13, FR-14, and FR-15:
  - FR-11: Start & resume attempt (deadline never resets)
  - FR-12: Autosave answers & recover saved answers on refresh + lock after expiry
  - FR-13: Submit once (double-submit safe) & background Auto-Submit on timeout
  - FR-14: Automatic grading calculates exact score and saves immutable Grade
  - FR-15: Block unauthorized extra attempts (allow only with UNUSED authorization)
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from flask.testing import FlaskClient

from src.controllers.attempt_controller import auto_submit_expired_attempts
from src.core.db_singleton import DatabaseConnection, utc_now
from src.repositories.attempt_repository import AttemptRepository
from src.repositories.grade_repository import GradeRepository
from tests.conftest import set_student_session


def test_start_resume_autosave_submit_and_auto_grade(
    client: FlaskClient, seeded: dict[str, Any]
) -> None:
    quiz_id = seeded["quiz_id"]
    student_id = seeded["student_id"]
    qq1, qq2, qq3 = seeded["qq_ids"]
    set_student_session(client, student_id)

    # FR-11: Start Attempt 1
    start_res = client.post(f"/api/quizzes/{quiz_id}/start")
    assert start_res.status_code == 201
    start_data = start_res.get_json()
    attempt_id = start_data["attempt"]["attempt_id"]
    original_deadline = start_data["attempt"]["deadline_at"]

    # Correct answers must NEVER be sent to the browser
    for q in start_data["questions"]:
        assert "correct_answer" not in q

    # FR-12: Autosave answers (q1 right = 2pts, q2 right = 3pts, q3 wrong = 0pts -> 5/6)
    r1 = client.post(
        f"/api/attempts/{attempt_id}/answer",
        json={"quiz_question_id": qq1, "selected_options": ["Singleton"]},
    )
    assert r1.status_code == 200
    assert r1.get_json()["message"] == "Saved"

    r2 = client.post(
        f"/api/attempts/{attempt_id}/answer",
        json={"quiz_question_id": qq2, "selected_options": ["Model", "View", "Controller"]},
    )
    assert r2.status_code == 200

    # FR-11 & FR-12: Resume after refresh keeps same deadline AND recovers saved answers
    resume_res = client.post(f"/api/quizzes/{quiz_id}/start")
    assert resume_res.status_code == 200
    resume_data = resume_res.get_json()
    assert resume_data["attempt"]["attempt_id"] == attempt_id
    assert resume_data["attempt"]["deadline_at"] == original_deadline
    assert resume_data["questions"][0]["saved_options"] == ["Singleton"]
    assert resume_data["questions"][1]["saved_options"] == ["Model", "View", "Controller"]

    # FR-13: Submit once + NFR-01 double-submit guard
    sub1 = client.post(f"/api/attempts/{attempt_id}/submit")
    assert sub1.status_code == 200
    assert sub1.get_json()["already_submitted"] is False

    sub2 = client.post(f"/api/attempts/{attempt_id}/submit")
    assert sub2.status_code == 200
    assert sub2.get_json()["already_submitted"] is True

    # FR-12: Cannot edit answers after submission
    after_edit = client.post(
        f"/api/attempts/{attempt_id}/answer",
        json={"quiz_question_id": qq3, "selected_options": ["False"]},
    )
    assert after_edit.status_code == 409

    # FR-14: Verify immutable auto-grade (5.0 / 6.0 = 83.33%)
    grade = GradeRepository().find_by_attempt(attempt_id)
    assert grade is not None
    assert float(grade.total_score) == 5.0
    assert float(grade.max_score) == 6.0
    assert float(grade.percentage) == 83.33


def test_block_unauthorized_extra_attempt_and_allow_authorized(
    client: FlaskClient, seeded: dict[str, Any]
) -> None:
    """FR-15: Rule A blocks 2nd attempt unless an UNUSED authorization exists."""
    quiz_id = seeded["quiz_id"]
    student_id = seeded["student_id"]
    set_student_session(client, student_id)

    # Complete Attempt 1
    attempt1_id = client.post(f"/api/quizzes/{quiz_id}/start").get_json()["attempt"]["attempt_id"]
    assert client.post(f"/api/attempts/{attempt1_id}/submit").status_code == 200

    # Try Attempt 2 without authorization -> 403 Forbidden
    blocked = client.post(f"/api/quizzes/{quiz_id}/start")
    assert blocked.status_code == 403
    assert "Attempt already used" in blocked.get_json()["error"]

    # Grant an UNUSED authorization (simulating Instructor approval — Rule B)
    db = DatabaseConnection()
    instructor = db.fetchone("SELECT user_id FROM users WHERE role = 'INSTRUCTOR' LIMIT 1")
    db.execute(
        """
        INSERT INTO attempt_authorizations (quiz_id, student_id, instructor_id, reason, status)
        VALUES (%s, %s, %s, 'Approved retake', 'UNUSED')
        """,
        (quiz_id, student_id, instructor["user_id"]),
    )

    # Attempt 2 now succeeds and consumes the authorization
    allowed = client.post(f"/api/quizzes/{quiz_id}/start")
    assert allowed.status_code == 201
    assert allowed.get_json()["attempt"]["attempt_number"] == 2
    assert allowed.get_json()["attempt"]["authorization_id"] is not None


def test_auto_submit_expired_attempt_on_timeout(
    client: FlaskClient, seeded: dict[str, Any]
) -> None:
    """FR-13 & FR-14: Expired attempts are auto-submitted and auto-graded."""
    quiz_id = seeded["quiz_id"]
    student_id = seeded["student_id"]
    qq1 = seeded["qq_ids"][0]
    set_student_session(client, student_id)

    attempt_id = client.post(f"/api/quizzes/{quiz_id}/start").get_json()["attempt"]["attempt_id"]
    client.post(
        f"/api/attempts/{attempt_id}/answer",
        json={"quiz_question_id": qq1, "selected_options": ["Singleton"]},
    )

    # Simulate server clock advancing past the 15-minute deadline
    processed = auto_submit_expired_attempts(now=utc_now() + timedelta(minutes=20))
    assert processed == 1

    attempt = AttemptRepository().find_by_id(attempt_id)
    assert attempt is not None
    assert attempt.status == "AUTO_SUBMITTED"
    assert attempt.submitted_at == attempt.deadline_at

    grade = GradeRepository().find_by_attempt(attempt_id)
    assert grade is not None
    assert float(grade.total_score) == 2.0


def test_quiz_taking_html_view_renders(
    client: FlaskClient, seeded: dict[str, Any]
) -> None:
    """Verify QuizTakingView HTML page renders navigator, timer, and confirm dialog."""
    set_student_session(client, seeded["student_id"])
    res = client.get(f"/quizzes/{seeded['quiz_id']}/take")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "Time Remaining" in html
    assert "Submit Quiz" in html
    assert "Question navigator" in html
    assert "Confirm &amp; submit" in html

    # Verify questions are locked once an attempt starts (SDD Table 5)
    db = DatabaseConnection()
    locked_rows = db.fetchall("SELECT is_locked FROM questions")
    assert all(int(r["is_locked"]) == 1 for r in locked_rows)


def test_extra_attempt_allowed_after_quiz_closes_with_valid_expiry(
    client: FlaskClient, seeded: dict[str, Any]
) -> None:
    """SRS Assumption A-8: Extra attempt with expires_at works even after quiz closes."""
    quiz_id = seeded["quiz_id"]
    student_id = seeded["student_id"]
    set_student_session(client, student_id)

    # Complete Attempt 1 while quiz is open
    a1 = client.post(f"/api/quizzes/{quiz_id}/start").get_json()["attempt"]["attempt_id"]
    assert client.post(f"/api/attempts/{a1}/submit").status_code == 200

    # Close the quiz window in DB
    db = DatabaseConnection()
    past = utc_now() - timedelta(minutes=10)
    db.execute("UPDATE quizzes SET closes_at = %s WHERE quiz_id = %s", (past, quiz_id))

    # Grant an extra attempt valid for 1 hour from now
    instructor = db.fetchone("SELECT user_id FROM users WHERE role = 'INSTRUCTOR' LIMIT 1")
    db.execute(
        """
        INSERT INTO attempt_authorizations (quiz_id, student_id, instructor_id, reason, expires_at, status)
        VALUES (%s, %s, %s, 'Late medical retake', %s, 'UNUSED')
        """,
        (quiz_id, student_id, instructor["user_id"], utc_now() + timedelta(hours=1)),
    )

    res = client.post(f"/api/quizzes/{quiz_id}/start")
    assert res.status_code == 201
    assert res.get_json()["attempt"]["attempt_number"] == 2
