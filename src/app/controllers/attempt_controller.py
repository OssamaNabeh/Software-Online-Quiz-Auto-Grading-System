"""
AttemptController — Flask Blueprint for FR-11, FR-12, FR-13, and FR-15 (Person C).

Routes (integrated with Person A's student_dashboard.html & security.py):
  - POST /quizzes/<quiz_id>/start      -> Start or resume attempt (FR-11, FR-15)
  - GET  /attempts/<attempt_id>/take   -> Render QuizTakingView (FR-11, FR-12)
  - POST /attempts/<attempt_id>/answer -> Autosave one answer (FR-12)
  - POST /attempts/<attempt_id>/submit -> Submit once + Auto-Grade (FR-13, FR-14, NFR-01)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models.attempt import Answer, AttemptAuthorization, QuizAttempt
from ..models.course import Course
from ..models.quiz import Question, Quiz, QuizQuestion
from ..utils.clock import now
from ..utils.security import current_user, log_audit, roles_required
from .grading_controller import GradingController

bp = Blueprint("attempts", __name__)


def _wants_json() -> bool:
    if request.is_json:
        return True
    accept = request.headers.get("Accept", "")
    return "application/json" in accept and "text/html" not in accept


def _remaining_seconds(attempt: QuizAttempt, current: datetime | None = None) -> int:
    if attempt.status in ("SUBMITTED", "AUTO_SUBMITTED"):
        return 0
    delta = int((attempt.deadline_at - (current or now())).total_seconds())
    return max(0, delta)


def _has_valid_extended_authorization(
    student_id: int, quiz_id: int, current: datetime
) -> bool:
    """SRS Assumption A-8: allow extra attempt after close if authorization has valid expiry."""
    auths = AttemptAuthorization.query.filter_by(
        quiz_id=quiz_id, student_id=student_id, status="UNUSED"
    ).all()
    return any(a.expires_at is not None and current <= a.expires_at for a in auths)


def _finalize_and_grade(
    attempt_id: int,
    final_status: str,
    submitted_at: datetime,
    actor_id: int | None = None,
) -> tuple[QuizAttempt | None, bool]:
    """FR-13 & NFR-01: Atomically finalize IN_PROGRESS -> SUBMITTED/AUTO_SUBMITTED and grade."""
    updated = (
        db.session.query(QuizAttempt)
        .filter(
            QuizAttempt.attempt_id == attempt_id,
            QuizAttempt.status == "IN_PROGRESS",
        )
        .update(
            {"status": final_status, "submitted_at": submitted_at},
            synchronize_session=False,
        )
    )
    db.session.commit()
    attempt = db.session.get(QuizAttempt, attempt_id)
    if updated == 0 or attempt is None:
        return attempt, False

    log_audit(
        "ATTEMPT_AUTO_SUBMITTED" if final_status == "AUTO_SUBMITTED" else "ATTEMPT_SUBMITTED",
        "QUIZ_ATTEMPT",
        target_id=attempt_id,
        actor_id=actor_id,
    )
    # SDD Section 4.1.2 internal call: AttemptController -> GradingController
    GradingController.grade_attempt(attempt_id)
    return attempt, True


def auto_submit_expired_attempts(current: datetime | None = None) -> int:
    """Background timer job (FR-13 / UC-19): auto-submit & grade all expired attempts."""
    ts = current or now()
    expired = (
        QuizAttempt.query.filter(
            QuizAttempt.status == "IN_PROGRESS",
            QuizAttempt.deadline_at <= ts,
        )
        .order_by(QuizAttempt.deadline_at.asc())
        .all()
    )
    count = 0
    for attempt in expired:
        _, transitioned = _finalize_and_grade(
            attempt.attempt_id, "AUTO_SUBMITTED", attempt.deadline_at, actor_id=None
        )
        if transitioned:
            count += 1
    return count


@bp.route("/quizzes/<int:quiz_id>/start", methods=["POST"])
@roles_required("STUDENT")
def start_attempt(quiz_id: int) -> Any:
    """FR-11, FR-15 & FR-04: Start a new attempt or resume an active IN_PROGRESS attempt."""
    student = current_user()
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None or quiz.status != "PUBLISHED":
        msg = "Quiz not found or not published."
        if _wants_json():
            return jsonify({"error": msg}), 404
        flash(msg, "error")
        return redirect(url_for("dashboard.student_dashboard"))

    course = db.session.get(Course, quiz.course_id)
    if course is None or not course.is_enrolled(student.user_id):
        log_audit("ACCESS_DENIED", "QUIZ", target_id=quiz_id, details={"reason": "NOT_ENROLLED"})
        msg = "You are not enrolled in this course."
        if _wants_json():
            return jsonify({"error": msg}), 403
        flash(msg, "error")
        return redirect(url_for("dashboard.student_dashboard"))

    current = now()
    active = QuizAttempt.query.filter_by(
        student_id=student.user_id, quiz_id=quiz_id, status="IN_PROGRESS"
    ).first()

    if active is not None and current > active.deadline_at:
        _finalize_and_grade(active.attempt_id, "AUTO_SUBMITTED", active.deadline_at, actor_id=None)
        active = None

    if active is not None:
        # FR-11: Resume existing attempt without resetting original deadline_at
        if _wants_json():
            return jsonify(_build_attempt_json(active, quiz, current)), 200
        return redirect(url_for("attempts.take_quiz", attempt_id=active.attempt_id))

    # Window check (with SRS Assumption A-8 support after close)
    if current < quiz.opens_at:
        msg = "This quiz is not open yet."
        if _wants_json():
            return jsonify({"error": msg}), 400
        flash(msg, "warning")
        return redirect(url_for("dashboard.student_dashboard"))
    if current > quiz.closes_at and not _has_valid_extended_authorization(
        student.user_id, quiz_id, current
    ):
        msg = "This quiz is closed."
        if _wants_json():
            return jsonify({"error": msg}), 400
        flash(msg, "warning")
        return redirect(url_for("dashboard.student_dashboard"))

    # FR-15 (Business Rules A & B): eligibility check + auth consumption + creation in 1 transaction
    prev_count = QuizAttempt.query.filter_by(
        student_id=student.user_id, quiz_id=quiz_id
    ).count()
    consumed_auth = None
    if prev_count >= 1:
        candidates = (
            AttemptAuthorization.query.filter_by(
                quiz_id=quiz_id, student_id=student.user_id, status="UNUSED"
            )
            .order_by(AttemptAuthorization.granted_at.asc())
            .all()
        )
        for cand in candidates:
            if cand.expires_at is None or current <= cand.expires_at:
                consumed_auth = cand
                break
        if consumed_auth is None:
            msg = "Attempt already used; contact your instructor"
            log_audit(
                "ATTEMPT_DENIED_RULE_A",
                "QUIZ",
                target_id=quiz_id,
                details={"reason": msg},
            )
            if _wants_json():
                return jsonify({"error": msg}), 403
            flash(msg, "error")
            return redirect(url_for("dashboard.student_dashboard"))

        consumed_auth.status = "USED"
        consumed_auth.consumed_at = current

    attempt = QuizAttempt(
        quiz_id=quiz_id,
        student_id=student.user_id,
        authorization_id=consumed_auth.authorization_id if consumed_auth else None,
        attempt_number=prev_count + 1,
        started_at=current,
        deadline_at=current + timedelta(minutes=quiz.duration_minutes),
        status="IN_PROGRESS",
    )
    db.session.add(attempt)

    # Lock all questions in this quiz once an attempt begins (SDD Table 5)
    q_ids = [
        qq.question_id
        for qq in QuizQuestion.query.filter_by(quiz_id=quiz_id).all()
    ]
    if q_ids:
        Question.query.filter(Question.question_id.in_(q_ids)).update(
            {"is_locked": True}, synchronize_session=False
        )

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = QuizAttempt.query.filter_by(
            student_id=student.user_id, quiz_id=quiz_id, status="IN_PROGRESS"
        ).first()
        if existing:
            if _wants_json():
                return jsonify(_build_attempt_json(existing, quiz, current)), 200
            return redirect(url_for("attempts.take_quiz", attempt_id=existing.attempt_id))
        msg = "Attempt already used; contact your instructor"
        if _wants_json():
            return jsonify({"error": msg}), 403
        flash(msg, "error")
        return redirect(url_for("dashboard.student_dashboard"))

    log_audit(
        "ATTEMPT_STARTED",
        "QUIZ_ATTEMPT",
        target_id=attempt.attempt_id,
        details={"quiz_id": quiz_id, "attempt_number": attempt.attempt_number},
    )

    if _wants_json():
        return jsonify(_build_attempt_json(attempt, quiz, current)), 201
    return redirect(url_for("attempts.take_quiz", attempt_id=attempt.attempt_id))


@bp.route("/attempts/<int:attempt_id>/take", methods=["GET"])
@roles_required("STUDENT")
def take_quiz(attempt_id: int) -> Any:
    """Render QuizTakingView (FR-11, FR-12, FR-13) with saved answers & server timer."""
    student = current_user()
    attempt = db.session.get(QuizAttempt, attempt_id)
    if attempt is None:
        flash("Attempt not found.", "error")
        return redirect(url_for("dashboard.student_dashboard"))
    if attempt.student_id != student.user_id:
        log_audit("ACCESS_DENIED", "QUIZ_ATTEMPT", target_id=attempt_id)
        return render_template(
            "errors/error.html",
            code=403,
            title="Access denied",
            message="You do not have permission to view this attempt.",
        ), 403

    current = now()
    if attempt.status == "IN_PROGRESS" and current > attempt.deadline_at:
        _finalize_and_grade(attempt.attempt_id, "AUTO_SUBMITTED", attempt.deadline_at, actor_id=None)
        flash("Time expired. Your answers were automatically submitted.", "warning")
        return redirect(url_for("dashboard.student_dashboard"))

    if attempt.status != "IN_PROGRESS":
        flash("This attempt has already been submitted.", "info")
        return redirect(url_for("dashboard.student_dashboard"))

    quiz = db.session.get(Quiz, attempt.quiz_id)
    payload = _build_attempt_json(attempt, quiz, current)
    return render_template(
        "quiz_take.html",
        attempt=payload["attempt"],
        quiz=payload["quiz"],
        questions=payload["questions"],
    )


@bp.route("/attempts/<int:attempt_id>/answer", methods=["POST"])
@roles_required("STUDENT")
def save_answer(attempt_id: int) -> Any:
    """FR-12: Autosave one answer immediately on the server with deadline check."""
    student = current_user()
    attempt = db.session.get(QuizAttempt, attempt_id)
    if attempt is None:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.student_id != student.user_id:
        log_audit("ACCESS_DENIED", "QUIZ_ATTEMPT", target_id=attempt_id)
        return jsonify({"error": "Forbidden: not your attempt."}), 403
    if attempt.status != "IN_PROGRESS":
        return jsonify({"error": "Attempt is already submitted and locked."}), 409

    current = now()
    if current > attempt.deadline_at:
        _finalize_and_grade(attempt_id, "AUTO_SUBMITTED", attempt.deadline_at, actor_id=None)
        return jsonify(
            {"error": "Time expired. Your quiz has been automatically submitted."}
        ), 409

    data = request.get_json(silent=True) or {}
    qq_id = data.get("quiz_question_id")
    selected = data.get("selected_options")
    if qq_id is None or selected is None:
        return jsonify({"error": "quiz_question_id and selected_options are required."}), 400
    if not isinstance(selected, list):
        selected = [selected]

    qq = QuizQuestion.query.filter_by(
        quiz_question_id=int(qq_id), quiz_id=attempt.quiz_id
    ).first()
    if qq is None:
        return jsonify({"error": "Question does not belong to this quiz."}), 400

    existing = Answer.query.filter_by(
        attempt_id=attempt_id, quiz_question_id=int(qq_id)
    ).first()
    clean_selected = [str(o) for o in selected]
    if existing is not None:
        existing.selected_options = clean_selected
        existing.saved_at = current
    else:
        db.session.add(
            Answer(
                attempt_id=attempt_id,
                quiz_question_id=int(qq_id),
                selected_options=clean_selected,
                saved_at=current,
            )
        )
    db.session.commit()

    return jsonify(
        {
            "message": "Saved",
            "remaining_seconds": _remaining_seconds(attempt, current),
        }
    ), 200


@bp.route("/attempts/<int:attempt_id>/submit", methods=["POST"])
@roles_required("STUDENT")
def submit_attempt(attempt_id: int) -> Any:
    """FR-13 & NFR-01: Submit attempt once (double-submit safe) and run Auto-Grading."""
    student = current_user()
    attempt = db.session.get(QuizAttempt, attempt_id)
    if attempt is None:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.student_id != student.user_id:
        log_audit("ACCESS_DENIED", "QUIZ_ATTEMPT", target_id=attempt_id)
        return jsonify({"error": "Forbidden: not your attempt."}), 403

    current = now()
    if current > attempt.deadline_at:
        final_status, submitted_at = "AUTO_SUBMITTED", attempt.deadline_at
    else:
        final_status, submitted_at = "SUBMITTED", current

    finalized, transitioned = _finalize_and_grade(
        attempt_id, final_status, submitted_at, actor_id=student.user_id
    )
    if not transitioned:
        return jsonify(
            {
                "message": "Attempt was already submitted.",
                "already_submitted": True,
                "status": finalized.status if finalized else None,
            }
        ), 200

    return jsonify(
        {
            "message": "Answers received. Results will be available once released by your instructor.",
            "already_submitted": False,
            "status": finalized.status if finalized else None,
        }
    ), 200


def _build_attempt_json(
    attempt: QuizAttempt, quiz: Quiz | None, current: datetime
) -> dict[str, Any]:
    saved_map = {
        a.quiz_question_id: list(a.selected_options)
        for a in Answer.query.filter_by(attempt_id=attempt.attempt_id).all()
    }
    rows = (
        db.session.query(QuizQuestion, Question)
        .join(Question, QuizQuestion.question_id == Question.question_id)
        .filter(QuizQuestion.quiz_id == attempt.quiz_id)
        .order_by(QuizQuestion.position.asc(), QuizQuestion.quiz_question_id.asc())
        .all()
    )
    questions = []
    for qq, q in rows:
        pts = float(qq.points_override) if qq.points_override is not None else float(q.points)
        # Never expose correct_answer to the student's browser
        questions.append(
            {
                "quiz_question_id": qq.quiz_question_id,
                "position": qq.position,
                "text": q.text,
                "type": q.type,
                "options": q.options,
                "points": pts,
                "saved_options": saved_map.get(qq.quiz_question_id, []),
            }
        )
    return {
        "attempt": {
            "attempt_id": attempt.attempt_id,
            "quiz_id": attempt.quiz_id,
            "student_id": attempt.student_id,
            "authorization_id": attempt.authorization_id,
            "attempt_number": attempt.attempt_number,
            "started_at": attempt.started_at.isoformat(),
            "deadline_at": attempt.deadline_at.isoformat(),
            "status": attempt.status,
            "remaining_seconds": _remaining_seconds(attempt, current),
        },
        "quiz": {
            "quiz_id": quiz.quiz_id,
            "title": quiz.title,
            "description": quiz.description,
            "duration_minutes": quiz.duration_minutes,
        }
        if quiz
        else None,
        "questions": questions,
    }
