
from flask import Blueprint, request, jsonify
from sqlalchemy import text
from ..extensions import db
from ..models.quiz import Question, QuestionBank
from ..utils.security import current_user

question_bp = Blueprint("questions", __name__, url_prefix="/questions")
bp = question_bp


def get_instructor_id():
    user = current_user()
    if user is None or user.role != "INSTRUCTOR":
        return None
    return user.user_id


@question_bp.route("/", methods=["POST"])
def create_question():

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    data = request.get_json(silent=True) or {}

    try:
        bank_id = data.get("bank_id")

        bank = QuestionBank.query.filter_by(
            bank_id=bank_id,
            instructor_id=instructor_id,
            is_archived=False
        ).first()

        if not bank:
            return jsonify({"error": "Question bank not found"}), 404

        question = Question(
            bank_id=bank.bank_id,
            text=data.get("text"),
            type=data.get("type"),
            options=data.get("options"),
            correct_answer=data.get("correct_answer"),
            points=data.get("points", 1),
            difficulty=data.get("difficulty", "MEDIUM"),
            topic=data.get("topic")
        )

        question.validate()

        db.session.add(question)
        db.session.commit()

        return jsonify({
            "message": "Question created successfully",
            "question_id": question.question_id
        }), 201

    except (ValueError, TypeError) as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not create question"}), 500


@question_bp.route("/<int:question_id>", methods=["PUT"])
def edit_question(question_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    data = request.get_json(silent=True) or {}

    question = Question.query.join(QuestionBank).filter(
        Question.question_id == question_id,
        QuestionBank.instructor_id == instructor_id
    ).first()

    if not question:
        return jsonify({"error": "Question not found"}), 404

    if question.status == "ARCHIVED":
        return jsonify({"error": "Archived questions cannot be edited"}), 400

    try:
        changes = {
            key: data[key]
            for key in [
                "text",
                "type",
                "options",
                "correct_answer",
                "points",
                "difficulty",
                "topic"
            ]
            if key in data
        }

        if not changes:
            return jsonify({"error": "No changes provided"}), 400

        if not question.is_locked:
            updated_question = question.edit(**changes)

        else:
            attempts_exist = db.session.execute(
                text("""
                    SELECT 1
                    FROM quiz_questions qq
                    JOIN quiz_attempts qa ON qa.quiz_id = qq.quiz_id
                    WHERE qq.question_id = :question_id
                    LIMIT 1
                """),
                {"question_id": question.question_id}
            ).first()

            if not attempts_exist:
                question.is_locked = False
                updated_question = question.edit(**changes)
                question.is_locked = True
            else:
                updated_question = question.edit(**changes)
                db.session.add(updated_question)

        db.session.commit()

        return jsonify({
            "message": "Question updated successfully",
            "question_id": updated_question.question_id,
            "copied_from_id": updated_question.copied_from_id
        }), 200

    except (ValueError, TypeError) as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not update question"}), 500


@question_bp.route("/<int:question_id>/archive", methods=["PATCH"])
def archive_question(question_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    question = Question.query.join(QuestionBank).filter(
        Question.question_id == question_id,
        QuestionBank.instructor_id == instructor_id
    ).first()

    if not question:
        return jsonify({"error": "Question not found"}), 404

    question.archive()

    db.session.commit()

    return jsonify({"message": "Question archived successfully"}), 200


@question_bp.route("/<int:question_id>", methods=["GET"])
def get_question(question_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    question = Question.query.join(QuestionBank).filter(
        Question.question_id == question_id,
        QuestionBank.instructor_id == instructor_id
    ).first()

    if not question:
        return jsonify({"error": "Question not found"}), 404

    return jsonify({
        "question_id": question.question_id,
        "bank_id": question.bank_id,
        "text": question.text,
        "type": question.type,
        "options": question.options,
        "correct_answer": question.correct_answer,
        "points": float(question.points),
        "difficulty": question.difficulty,
        "topic": question.topic,
        "status": question.status,
        "is_locked": question.is_locked
    }), 200
