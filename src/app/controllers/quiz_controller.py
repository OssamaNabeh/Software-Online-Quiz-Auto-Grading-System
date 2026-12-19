
from datetime import datetime
from flask import Blueprint, request, jsonify, render_template
from sqlalchemy import text
from ..extensions import db
from ..models.quiz import Quiz, QuizQuestion, Question, QuestionBank
from ..utils.security import current_user

quiz_bp = Blueprint("quizzes", __name__, url_prefix="/quizzes")
bp = quiz_bp


def get_instructor_id():
    user = current_user()
    if user is None or user.role != "INSTRUCTOR":
        return None
    return user.user_id


def parse_datetime(value):

    if not value:
        raise ValueError("Date and time are required")

    try:
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError("Invalid date and time format")


def get_owned_quiz(quiz_id, instructor_id):

    return Quiz.query.filter_by(
        quiz_id=quiz_id,
        instructor_id=instructor_id
    ).first()


@quiz_bp.route("/create", methods=["GET"])
def quiz_form():

    instructor_id = get_instructor_id()

    if not instructor_id:
        return "Instructor login required", 403

    banks = QuestionBank.query.filter_by(
        instructor_id=instructor_id,
        is_archived=False
    ).all()

    return render_template(
        "quiz_form.html",
        banks=banks,
        quiz=None
    )


@quiz_bp.route("/", methods=["GET"])
def list_quizzes():

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    quizzes = Quiz.query.filter_by(
        instructor_id=instructor_id
    ).order_by(Quiz.created_at.desc()).all()

    result = []

    for quiz in quizzes:
        result.append({
            "quiz_id": quiz.quiz_id,
            "title": quiz.title,
            "status": quiz.status,
            "duration_minutes": quiz.duration_minutes,
            "opens_at": quiz.opens_at.isoformat(),
            "closes_at": quiz.closes_at.isoformat(),
            "question_count": len(quiz.quiz_questions)
        })

    return jsonify(result), 200


@quiz_bp.route("/", methods=["POST"])
def create_quiz():

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    data = request.get_json(silent=True) or {}

    try:
        quiz = Quiz(
            course_id=data.get("course_id"),
            instructor_id=instructor_id,
            title=data.get("title"),
            description=data.get("description"),
            duration_minutes=data.get("duration_minutes"),
            opens_at=parse_datetime(data.get("opens_at")),
            closes_at=parse_datetime(data.get("closes_at")),
            grade_policy=data.get("grade_policy", "FIRST"),
            shuffle_questions=data.get("shuffle_questions", False),
            status="DRAFT"
        )

        quiz.validate()

        db.session.add(quiz)
        db.session.flush()

        mode = data.get("mode", "manual")

        if mode == "manual":
            selected_questions = data.get("questions", [])

            for index, item in enumerate(selected_questions, start=1):

                question = Question.query.join(QuestionBank).filter(
                    Question.question_id == item.get("question_id"),
                    QuestionBank.instructor_id == instructor_id,
                    Question.status == "ACTIVE"
                ).first()

                if not question:
                    raise ValueError("One of the selected questions is unavailable")

                quiz.add_question(
                    question=question,
                    position=index,
                    points_override=item.get("points_override")
                )

        elif mode == "generate":
            bank_id = data.get("bank_id")
            topic = data.get("topic")
            difficulty = data.get("difficulty")
            count = data.get("question_count")

            bank = QuestionBank.query.filter_by(
                bank_id=bank_id,
                instructor_id=instructor_id,
                is_archived=False
            ).first()

            if not bank:
                raise ValueError("Question bank not found")

            if not isinstance(count, int) or count < 1:
                raise ValueError("Question count must be a positive integer")

            query = Question.query.filter_by(
                bank_id=bank_id,
                status="ACTIVE"
            )

            if topic:
                query = query.filter(Question.topic == topic)

            if difficulty:
                query = query.filter(Question.difficulty == difficulty)

            selected_questions = query.order_by(db.func.rand()).limit(count).all()

            if len(selected_questions) < count:
                raise ValueError("Not enough questions match these filters")

            for index, question in enumerate(selected_questions, start=1):
                quiz.add_question(question, index)

        else:
            raise ValueError("Invalid quiz creation mode")

        db.session.commit()

        return jsonify({
            "message": "Quiz draft created successfully",
            "quiz_id": quiz.quiz_id,
            "status": quiz.status,
            "question_count": len(quiz.quiz_questions)
        }), 201

    except (ValueError, TypeError) as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not create quiz"}), 500


@quiz_bp.route("/<int:quiz_id>", methods=["GET"])
def get_quiz(quiz_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    quiz = get_owned_quiz(quiz_id, instructor_id)

    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404

    return jsonify({
        "quiz_id": quiz.quiz_id,
        "course_id": quiz.course_id,
        "title": quiz.title,
        "description": quiz.description,
        "duration_minutes": quiz.duration_minutes,
        "opens_at": quiz.opens_at.isoformat(),
        "closes_at": quiz.closes_at.isoformat(),
        "status": quiz.status,
        "shuffle_questions": quiz.shuffle_questions,
        "grade_policy": quiz.grade_policy,
        "questions": [
            {
                "question_id": item.question_id,
                "text": item.question.text,
                "position": item.position,
                "points": float(
                    item.points_override
                    if item.points_override is not None
                    else item.question.points
                )
            }
            for item in quiz.quiz_questions
        ]
    }), 200


@quiz_bp.route("/<int:quiz_id>", methods=["PUT"])
def update_quiz(quiz_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    quiz = get_owned_quiz(quiz_id, instructor_id)

    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404

    if quiz.status == "PUBLISHED":
        return jsonify({"error": "Unpublish the quiz before editing"}), 400

    data = request.get_json(silent=True) or {}

    try:
        fields = [
            "title",
            "description",
            "duration_minutes",
            "grade_policy",
            "shuffle_questions"
        ]

        for field in fields:
            if field in data:
                setattr(quiz, field, data[field])

        if "course_id" in data:
            quiz.course_id = data["course_id"]

        if "opens_at" in data:
            quiz.opens_at = parse_datetime(data["opens_at"])

        if "closes_at" in data:
            quiz.closes_at = parse_datetime(data["closes_at"])

        quiz.validate()

        if "questions" in data:
            QuizQuestion.query.filter_by(quiz_id=quiz.quiz_id).delete()

            for index, item in enumerate(data["questions"], start=1):

                question = Question.query.join(QuestionBank).filter(
                    Question.question_id == item.get("question_id"),
                    QuestionBank.instructor_id == instructor_id,
                    Question.status == "ACTIVE"
                ).first()

                if not question:
                    raise ValueError("Selected question is unavailable")

                quiz.add_question(
                    question,
                    index,
                    item.get("points_override")
                )

        db.session.commit()

        return jsonify({"message": "Quiz updated successfully"}), 200

    except (ValueError, TypeError) as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not update quiz"}), 500


@quiz_bp.route("/<int:quiz_id>/publish", methods=["PATCH"])
def publish_quiz(quiz_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    quiz = get_owned_quiz(quiz_id, instructor_id)

    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404

    try:
        quiz.publish()
        db.session.commit()

        return jsonify({"message": "Quiz published successfully"}), 200

    except ValueError as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400


@quiz_bp.route("/<int:quiz_id>/unpublish", methods=["PATCH"])
def unpublish_quiz(quiz_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    quiz = get_owned_quiz(quiz_id, instructor_id)

    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404

    quiz.unpublish()
    db.session.commit()

    return jsonify({"message": "Quiz moved to draft successfully"}), 200


@quiz_bp.route("/<int:quiz_id>", methods=["DELETE"])
def delete_quiz(quiz_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    quiz = get_owned_quiz(quiz_id, instructor_id)

    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404

    if quiz.status != "DRAFT":
        return jsonify({"error": "Only draft quizzes can be deleted"}), 400

    attempts_exist = db.session.execute(
        text("""
            SELECT 1
            FROM quiz_attempts
            WHERE quiz_id = :quiz_id
            LIMIT 1
        """),
        {"quiz_id": quiz_id}
    ).first()

    if attempts_exist:
        return jsonify({"error": "A quiz with attempts cannot be deleted"}), 400

    QuizQuestion.query.filter_by(quiz_id=quiz.quiz_id).delete()
    db.session.delete(quiz)
    db.session.commit()

    return jsonify({"message": "Quiz deleted successfully"}), 200
