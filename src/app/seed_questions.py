from .extensions import db
from .models import Question, QuestionBank, QuizQuestion


def seed_questions(instructor, quiz):

    bank = QuestionBank.query.filter_by(
        name="CSAI 203 Demo Bank",
        instructor_id=instructor.user_id
    ).first()

    if not bank:
        bank = QuestionBank(
            name="CSAI 203 Demo Bank",
            topic="Software Engineering",
            instructor_id=instructor.user_id
        )

        db.session.add(bank)
        db.session.flush()

    if QuizQuestion.query.filter_by(
        quiz_id=quiz.quiz_id
    ).count() > 0:
        return

    questions = [
        Question(
            bank_id=bank.bank_id,
            text="Which design pattern guarantees one shared instance?",
            type="SINGLE_CHOICE",
            options=["Singleton", "Factory", "Strategy", "Observer"],
            correct_answer=["Singleton"],
            points=2,
            difficulty="EASY"
        ),

        Question(
            bank_id=bank.bank_id,
            text="Is Python an interpreted language?",
            type="TRUE_FALSE",
            options=["True", "False"],
            correct_answer=["True"],
            points=1,
            difficulty="EASY"
        )
    ]

    db.session.add_all(questions)
    db.session.flush()

    for position, question in enumerate(questions, start=1):

        db.session.add(
            QuizQuestion(
                quiz_id=quiz.quiz_id,
                question_id=question.question_id,
                position=position
            )
        )