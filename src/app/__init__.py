from flask import Flask
from src.app.config import Config
from src.app.extensions import db


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    # Import all models so SQLAlchemy registers all database tables
    from src.app.models.user import User, Administrator, Instructor, Student
    from src.app.models.course import Course, Enrollment
    from src.app.models.question import Question
    from src.app.models.question_bank import QuestionBank
    from src.app.models.quiz import Quiz
    from src.app.models.quiz_question import QuizQuestion

    # Import controllers
    from src.app.controllers.question_controller import question_bp
    from src.app.controllers.question_bank_controller import question_bank_bp
    from src.app.controllers.quiz_controller import quiz_bp

    # Register routes
    app.register_blueprint(question_bp)
    app.register_blueprint(question_bank_bp)
    app.register_blueprint(quiz_bp)

    with app.app_context():
        db.create_all()

    return app