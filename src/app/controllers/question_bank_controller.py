
from flask import Blueprint, request, jsonify, render_template
from ..extensions import db
from ..models.quiz import QuestionBank, Question
from ..utils.security import current_user

question_bank_bp = Blueprint(
    "question_banks",
    __name__,
    url_prefix="/question-banks"
)
bp = question_bank_bp


def get_instructor_id():
    user = current_user()
    if user is None or user.role != "INSTRUCTOR":
        return None
    return user.user_id


@question_bank_bp.route("/", methods=["GET"])
def list_banks():

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    banks = QuestionBank.query.filter_by(
        instructor_id=instructor_id,
        is_archived=False
    ).order_by(QuestionBank.created_at.desc()).all()

    result = []

    for bank in banks:
        result.append({
            "bank_id": bank.bank_id,
            "name": bank.name,
            "topic": bank.topic,
            "question_count": len([
                q for q in bank.questions if q.status == "ACTIVE"
            ])
        })

    return jsonify(result), 200


@question_bank_bp.route("/", methods=["POST"])
def create_bank():

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    data = request.get_json(silent=True) or {}

    try:
        bank = QuestionBank(
            name=data.get("name"),
            topic=data.get("topic"),
            instructor_id=instructor_id
        )

        bank.validate()

        db.session.add(bank)
        db.session.commit()

        return jsonify({
            "message": "Question bank created successfully",
            "bank_id": bank.bank_id
        }), 201

    except (ValueError, TypeError) as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not create question bank"}), 500


@question_bank_bp.route("/<int:bank_id>", methods=["GET"])
def get_bank(bank_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    bank = QuestionBank.query.filter_by(
        bank_id=bank_id,
        instructor_id=instructor_id,
        is_archived=False
    ).first()

    if not bank:
        return jsonify({"error": "Question bank not found"}), 404

    topic = request.args.get("topic")
    difficulty = request.args.get("difficulty")

    query = Question.query.filter_by(
        bank_id=bank_id,
        status="ACTIVE"
    )

    if topic:
        query = query.filter(Question.topic == topic)

    if difficulty:
        query = query.filter(Question.difficulty == difficulty)

    questions = query.order_by(Question.question_id.desc()).all()

    result = []

    for question in questions:
        result.append({
            "question_id": question.question_id,
            "text": question.text,
            "type": question.type,
            "options": question.options,
            "points": float(question.points),
            "difficulty": question.difficulty,
            "topic": question.topic,
            "is_locked": question.is_locked
        })

    return jsonify({
        "bank_id": bank.bank_id,
        "name": bank.name,
        "topic": bank.topic,
        "questions": result
    }), 200


@question_bank_bp.route("/<int:bank_id>", methods=["PUT"])
def update_bank(bank_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    bank = QuestionBank.query.filter_by(
        bank_id=bank_id,
        instructor_id=instructor_id,
        is_archived=False
    ).first()

    if not bank:
        return jsonify({"error": "Question bank not found"}), 404

    data = request.get_json(silent=True) or {}

    try:
        if "name" in data:
            if not data["name"] or not data["name"].strip():
                raise ValueError("Bank name cannot be empty")
            bank.name = data["name"].strip()

        if "topic" in data:
            bank.topic = data["topic"]

        db.session.commit()

        return jsonify({"message": "Question bank updated successfully"}), 200

    except ValueError as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not update question bank"}), 500


@question_bank_bp.route("/<int:bank_id>/archive", methods=["PATCH"])
def archive_bank(bank_id):

    instructor_id = get_instructor_id()

    if not instructor_id:
        return jsonify({"error": "Instructor login required"}), 403

    bank = QuestionBank.query.filter_by(
        bank_id=bank_id,
        instructor_id=instructor_id,
        is_archived=False
    ).first()

    if not bank:
        return jsonify({"error": "Question bank not found"}), 404

    bank.archive()
    db.session.commit()

    return jsonify({"message": "Question bank archived successfully"}), 200



@question_bank_bp.route("/page", methods=["GET"])
def question_bank_page():

    instructor_id = get_instructor_id()

    if not instructor_id:
        return "Instructor login required", 403

    return render_template("question_bank.html")