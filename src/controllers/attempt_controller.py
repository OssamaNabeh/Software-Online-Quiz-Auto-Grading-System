"""
AttemptController — Flask Blueprint for FR-11, FR-12, FR-13, and FR-15.

Routes:
  - GET  /quizzes/<quiz_id>/take           -> Render QuizTakingView (start or resume)
  - POST /api/quizzes/<quiz_id>/start      -> Start or resume attempt (FR-11, FR-15)
  - GET  /api/attempts/<attempt_id>        -> Get current attempt state + saved answers
  - POST /api/attempts/<attempt_id>/answer -> Autosave one answer (FR-12)
  - POST /api/attempts/<attempt_id>/submit -> Submit once + auto-grade (FR-13, FR-14)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask import Blueprint, jsonify, render_template, request, session

from src.controllers.grading_controller import GradingController
from src.core.db_singleton import utc_now
from src.models.quiz_attempt_models import parse_dt
from src.repositories.attempt_repository import AttemptEligibilityError, AttemptRepository

attempt_bp = Blueprint("attempts", __name__)


def _current_student_id() -> int | None:
    if session.get("role") != "STUDENT":
        return None
    uid = session.get("user_id")
    return int(uid) if uid is not None else None


@attempt_bp.route("/quizzes/<int:quiz_id>/take", methods=["GET"])
def take_quiz_page(quiz_id: int) -> Any:
    """Render the interactive Quiz-Taking HTML page (FR-11, FR-12, FR-13)."""
    student_id = _current_student_id()
    if student_id is None:
        return render_template(
            "quiz_take.html",
            error="Please log in as a student to take this quiz.",
            attempt=None,
            quiz=None,
            questions=[],
        ), 401

    attempt_repo = AttemptRepository()
    result, status_code = _start_or_resume_workflow(attempt_repo, quiz_id, student_id)
    if status_code not in (200, 201):
        return render_template(
            "quiz_take.html",
            error=result.get("error", "Unable to start quiz."),
            attempt=None,
            quiz=None,
            questions=[],
        ), status_code

    return render_template(
        "quiz_take.html",
        error=None,
        attempt=result["attempt"],
        quiz=result["quiz"],
        questions=result["questions"],
    ), 200


@attempt_bp.route("/api/quizzes/<int:quiz_id>/start", methods=["POST"])
def start_attempt_api(quiz_id: int) -> Any:
    """FR-11 & FR-15: Start a new attempt or resume an active one."""
    student_id = _current_student_id()
    if student_id is None:
        return jsonify({"error": "Student login required."}), 401

    attempt_repo = AttemptRepository()
    result, status_code = _start_or_resume_workflow(attempt_repo, quiz_id, student_id)
    return jsonify(result), status_code


@attempt_bp.route("/api/attempts/<int:attempt_id>", methods=["GET"])
def get_attempt_api(attempt_id: int) -> Any:
    """Return attempt timer + saved answers so a refreshed page recovers state (FR-11/12)."""
    student_id = _current_student_id()
    if student_id is None:
        return jsonify({"error": "Student login required."}), 401

    attempt_repo = AttemptRepository()
    attempt = attempt_repo.find_by_id(attempt_id)
    if attempt is None:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.student_id != student_id:
        return jsonify({"error": "Forbidden: this attempt belongs to another student."}), 403

    quiz = attempt_repo.get_quiz(attempt.quiz_id)
    return jsonify(_build_attempt_payload(attempt_repo, attempt, quiz)), 200


@attempt_bp.route("/api/attempts/<int:attempt_id>/answer", methods=["POST"])
def save_answer_api(attempt_id: int) -> Any:
    """FR-12: Save one answer immediately on the server (checks server deadline)."""
    student_id = _current_student_id()
    if student_id is None:
        return jsonify({"error": "Student login required."}), 401

    attempt_repo = AttemptRepository()
    attempt = attempt_repo.find_by_id(attempt_id)
    if attempt is None:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.student_id != student_id:
        return jsonify({"error": "Forbidden: this attempt belongs to another student."}), 403
    if attempt.is_finalized:
        return jsonify({"error": "Attempt is already submitted and locked."}), 409

    now = utc_now()
    if attempt.is_expired(now=now):
        _finalize_and_grade(attempt_repo, attempt_id, "AUTO_SUBMITTED", attempt.deadline_at)
        return jsonify(
            {"error": "Time expired. Your quiz has been automatically submitted."}
        ), 409

    data = request.get_json(silent=True) or {}
    quiz_question_id = data.get("quiz_question_id")
    selected_options = data.get("selected_options")
    if quiz_question_id is None or selected_options is None:
        return jsonify({"error": "quiz_question_id and selected_options are required."}), 400
    if not isinstance(selected_options, list):
        selected_options = [selected_options]

    valid_ids = {int(q["quiz_question_id"]) for q in attempt_repo.get_quiz_questions(attempt.quiz_id)}
    if int(quiz_question_id) not in valid_ids:
        return jsonify({"error": "Invalid question for this quiz."}), 400

    saved = attempt_repo.save_answer(
        attempt_id=attempt_id,
        quiz_question_id=int(quiz_question_id),
        selected_options=[str(o) for o in selected_options],
        saved_at=now,
    )
    return jsonify(
        {
            "message": "Saved",
            "answer": saved.to_dict(),
            "remaining_seconds": attempt.remaining_seconds(now=now),
        }
    ), 200


@attempt_bp.route("/api/attempts/<int:attempt_id>/submit", methods=["POST"])
def submit_attempt_api(attempt_id: int) -> Any:
    """FR-13 & FR-14: Submit attempt once (double-submit safe) and run Auto-Grading."""
    student_id = _current_student_id()
    if student_id is None:
        return jsonify({"error": "Student login required."}), 401

    attempt_repo = AttemptRepository()
    attempt = attempt_repo.find_by_id(attempt_id)
    if attempt is None:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.student_id != student_id:
        return jsonify({"error": "Forbidden: this attempt belongs to another student."}), 403

    now = utc_now()
    if attempt.is_expired(now=now):
        final_status, submitted_at = "AUTO_SUBMITTED", attempt.deadline_at
    else:
        final_status, submitted_at = "SUBMITTED", now

    finalized, transitioned = _finalize_and_grade(
        attempt_repo, attempt_id, final_status, submitted_at, actor_id=student_id
    )
    if not transitioned:
        return jsonify(
            {
                "message": "Attempt was already submitted.",
                "already_submitted": True,
                "attempt": finalized.to_dict() if finalized else None,
            }
        ), 200

    return jsonify(
        {
            "message": "Answers received. Results will be available once released by your instructor.",
            "already_submitted": False,
            "attempt": finalized.to_dict() if finalized else None,
        }
    ), 200


def auto_submit_expired_attempts(now: datetime | None = None) -> int:
    """Background job (FR-13): auto-submit & grade all expired IN_PROGRESS attempts."""
    attempt_repo = AttemptRepository()
    expired = attempt_repo.find_expired_in_progress(now=now)
    count = 0
    for attempt in expired:
        _, transitioned = _finalize_and_grade(
            attempt_repo, attempt.attempt_id, "AUTO_SUBMITTED", attempt.deadline_at
        )
        if transitioned:
            count += 1
    return count


def _start_or_resume_workflow(
    attempt_repo: AttemptRepository, quiz_id: int, student_id: int
) -> tuple[dict[str, Any], int]:
    quiz = attempt_repo.get_quiz(quiz_id)
    if quiz is None or quiz["status"] != "PUBLISHED":
        return {"error": "Quiz not found or not published."}, 404

    if not attempt_repo.is_student_enrolled(int(quiz["course_id"]), student_id):
        attempt_repo.log_audit(
            "ACCESS_DENIED", "QUIZ", actor_id=student_id, target_id=quiz_id
        )
        return {"error": "You are not enrolled in this course."}, 403

    now = utc_now()
    active = attempt_repo.find_in_progress(student_id, quiz_id)
    if active is not None and active.is_expired(now=now):
        _finalize_and_grade(attempt_repo, active.attempt_id, "AUTO_SUBMITTED", active.deadline_at)
        active = None

    if active is None:
        opens_at = parse_dt(quiz["opens_at"])
        closes_at = parse_dt(quiz["closes_at"])
        if opens_at and now < opens_at:
            return {"error": "This quiz is not open yet."}, 400
        if closes_at and now > closes_at:
            # SRS Assumption A-8: allow extra attempt after close if authorization has valid expiry
            if not attempt_repo.has_valid_extended_authorization(student_id, quiz_id, now=now):
                return {"error": "This quiz is closed."}, 400

    try:
        attempt, is_new = attempt_repo.start_or_resume_atomic(
            student_id=student_id,
            quiz_id=quiz_id,
            duration_minutes=int(quiz["duration_minutes"]),
            now=now,
        )
    except AttemptEligibilityError as exc:
        attempt_repo.log_audit(
            "ATTEMPT_DENIED_RULE_A",
            "QUIZ",
            actor_id=student_id,
            target_id=quiz_id,
            details={"reason": str(exc)},
        )
        return {"error": str(exc)}, 403

    if is_new:
        attempt_repo.log_audit(
            "ATTEMPT_STARTED",
            "QUIZ_ATTEMPT",
            actor_id=student_id,
            target_id=attempt.attempt_id,
            details={"quiz_id": quiz_id, "attempt_number": attempt.attempt_number},
        )

    return _build_attempt_payload(attempt_repo, attempt, quiz, now=now), (201 if is_new else 200)


def _finalize_and_grade(
    attempt_repo: AttemptRepository,
    attempt_id: int,
    final_status: str,
    submitted_at: datetime,
    actor_id: int | None = None,
) -> tuple[Any, bool]:
    finalized, transitioned = attempt_repo.finalize_attempt_atomic(
        attempt_id, final_status, submitted_at
    )
    if transitioned and finalized is not None:
        attempt_repo.log_audit(
            "ATTEMPT_AUTO_SUBMITTED" if final_status == "AUTO_SUBMITTED" else "ATTEMPT_SUBMITTED",
            "QUIZ_ATTEMPT",
            actor_id=actor_id,
            target_id=attempt_id,
        )
        # SDD 4.1.2: AttemptController invokes GradingController internally
        GradingController.grade_attempt(attempt_id)
    return finalized, transitioned


def _build_attempt_payload(
    attempt_repo: AttemptRepository,
    attempt: Any,
    quiz: dict[str, Any] | None,
    now: datetime | None = None,
) -> dict[str, Any]:
    saved_map = {
        a.quiz_question_id: a.selected_options
        for a in attempt_repo.get_answers_for_attempt(attempt.attempt_id)
    }
    questions = []
    for q in attempt_repo.get_quiz_questions(attempt.quiz_id):
        # Never send `correct_answer` to the student's browser!
        questions.append(
            {
                "quiz_question_id": int(q["quiz_question_id"]),
                "position": int(q["position"]),
                "text": q["text"],
                "type": q["type"],
                "options": q["options"],
                "points": q["effective_points"],
                "saved_options": saved_map.get(int(q["quiz_question_id"]), []),
            }
        )
    return {
        "attempt": attempt.to_dict(now=now),
        "quiz": {
            "quiz_id": int(quiz["quiz_id"]),
            "title": quiz["title"],
            "description": quiz["description"],
            "duration_minutes": int(quiz["duration_minutes"]),
        }
        if quiz
        else None,
        "questions": questions,
    }
