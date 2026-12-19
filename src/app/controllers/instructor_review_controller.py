from flask import Blueprint, jsonify, request, Response

from src.app.controllers.course_controller import enrollments

from ..extensions import db
from ..models.quiz import Quiz, QuizQuestion, Question
from ..models.attempt import QuizAttempt, Answer, Grade
from ..models.course import Enrollment
from ..models.user import User
from ..utils.security import current_user, roles_required
from ..adapters import get_export_adapter

bp = Blueprint("instructor_review", __name__,
               url_prefix="/instructor/quizzes")


def get_owned_quiz(quiz_id):
    user = current_user()

    return Quiz.query.filter_by(
        quiz_id=quiz_id,
        instructor_id=user.user_id
    ).first()


@bp.route("/<int:quiz_id>/attempts", methods=["GET"])
@roles_required("INSTRUCTOR")
def list_attempts(quiz_id):

    quiz = get_owned_quiz(quiz_id)

    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404

    attempts = QuizAttempt.query.filter_by(
        quiz_id=quiz_id
    ).order_by(QuizAttempt.attempt_number).all()

    result = []

    for attempt in attempts:

        student = db.session.get(User, attempt.student_id)

        grade = Grade.query.filter_by(
            attempt_id=attempt.attempt_id
        ).first()

        result.append({
            "attempt_id": attempt.attempt_id,
            "student_id": student.user_id,
            "student_name": student.full_name,
            "attempt_number": attempt.attempt_number,
            "status": attempt.status,
            "started_at": attempt.started_at.isoformat(),
            "submitted_at": (
                attempt.submitted_at.isoformat()
                if attempt.submitted_at else None
            ),
            "score": (
                float(grade.percentage) if grade else None
            )
        })

    return jsonify(result), 200



@bp.route("/attempts/<int:attempt_id>", methods=["GET"])
@roles_required("INSTRUCTOR")
def review_attempt(attempt_id):

    attempt = db.session.get(QuizAttempt, attempt_id)

    if not attempt:
        return jsonify({"error": "Attempt not found"}), 404

    quiz = get_owned_quiz(attempt.quiz_id)

    if not quiz:
        return jsonify({"error": "Access denied"}), 403

    answers = Answer.query.filter_by(
        attempt_id=attempt_id
    ).all()

    result = []

    for answer in answers:

        qq = db.session.get(
            QuizQuestion,
            answer.quiz_question_id
        )

        question = db.session.get(
            Question,
            qq.question_id
        )

        result.append({
            "question": question.text,
            "selected_answer": answer.selected_options,
            "correct_answer": question.correct_answer,
            "is_correct": answer.is_correct,
            "points": float(answer.awarded_points or 0)
        })

    return jsonify({
        "attempt_id": attempt_id,
        "status": attempt.status,
        "answers": result
    }), 200


@bp.route("/<int:quiz_id>/statistics", methods=["GET"])
@roles_required("INSTRUCTOR")
def quiz_statistics(quiz_id):

    quiz = get_owned_quiz(quiz_id)

    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404

    enrollments = Enrollment.query.filter_by(
        course_id=quiz.course_id
    ).count()

    attempts = QuizAttempt.query.filter_by(
        quiz_id=quiz_id
    ).all()

    completed = [
        a for a in attempts
        if a.status in ["SUBMITTED", "AUTO_SUBMITTED"]
    ]

    completed_students = set(
        attempt.student_id for attempt in completed
    )

    student_grades = {}

    for attempt in completed:

        grade = Grade.query.filter_by(
            attempt_id=attempt.attempt_id
        ).first()

        if grade:
            student_grades.setdefault(
                attempt.student_id, []
            ).append((attempt, float(grade.percentage)))

    official_grades = []

    for student_id, grades in student_grades.items():

        grades.sort(key=lambda x: x[0].attempt_number)

        if quiz.grade_policy == "FIRST":
            official_grades.append(grades[0][1])

        elif quiz.grade_policy == "LATEST":
            official_grades.append(grades[-1][1])

        else:
            official_grades.append(
                max(g[1] for g in grades)
            )

    values = sorted(official_grades)

    count = len(values)

    mean = sum(values) / count if count else 0

    if count:
        middle = count // 2

        if count % 2 == 0:
            median = (values[middle - 1] + values[middle]) / 2
        else:
            median = values[middle]
    else:
        median = 0

    distribution = {}

    for i in range(0, 100, 10):
        distribution[f"{i}-{i+9}"] = sum(
            1 for grade in values
            if i <= grade < i + 10
        )

    distribution["100"] = sum(
        1 for grade in values if grade == 100
    )

    question_rates = []

    for item in quiz.quiz_questions:

        answers = Answer.query.join(
            QuizAttempt,
            Answer.attempt_id == QuizAttempt.attempt_id
        ).filter(
            QuizAttempt.quiz_id == quiz_id,
            QuizAttempt.status.in_(["SUBMITTED", "AUTO_SUBMITTED"]),
            Answer.quiz_question_id == item.quiz_question_id
        ).all()

        total = len(answers)

        correct = sum(
            1 for answer in answers
            if answer.is_correct is True
        )

        question_rates.append({
            "question_id": item.question_id,
            "correct_count": correct,
            "total_answers": total,
            "correct_rate": round(
                correct / total * 100, 2
            ) if total else 0
        })

    return jsonify({
        "students": enrollments,
        "attempts": len(attempts),
        "completion_rate": (
            len(completed_students) / enrollments * 100
            if enrollments else 0
        ),
        "mean": round(mean, 2),
        "median": round(median, 2),
        "minimum": min(values) if values else 0,
        "maximum": max(values) if values else 0,
        "distribution": distribution,
        "question_correct_rates": question_rates,
    }), 200


@bp.route("/<int:quiz_id>/export", methods=["GET"])
@roles_required("INSTRUCTOR")
def export_grades(quiz_id):

    quiz = get_owned_quiz(quiz_id)

    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404

    attempts = QuizAttempt.query.filter_by(
        quiz_id=quiz_id
    ).all()

    grades = {}

    for attempt in attempts:

        if attempt.status not in ["SUBMITTED", "AUTO_SUBMITTED"]:
            continue

        grade = Grade.query.filter_by(
            attempt_id=attempt.attempt_id
        ).first()

        if not grade:
            continue

        student_id = attempt.student_id

        if student_id not in grades:
            grades[student_id] = []

        grades[student_id].append(
            (attempt.attempt_number, float(grade.percentage))
        )

    headers = ["Student ID", "Student Name", "Score"]
    export_rows = []

    for student_id, student_grades in grades.items():

        student_grades.sort(key=lambda x: x[0])

        if quiz.grade_policy == "FIRST":
            score = student_grades[0][1]

        elif quiz.grade_policy == "LATEST":
            score = student_grades[-1][1]

        else:
            score = max(g[1] for g in student_grades)

        student = db.session.get(User, student_id)
        export_rows.append([student_id, student.full_name, score])

    fmt = request.args.get("format", "csv")
    try:
        adapter = get_export_adapter(fmt)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    payload = adapter.export(headers, export_rows, f"quiz_{quiz_id}_grades")

    return Response(
        payload.content,
        mimetype=payload.mimetype,
        headers={
            "Content-Disposition":
            f"attachment; filename={payload.filename}"
        }
    )