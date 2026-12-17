"""FR-20 / Rule D - what a student may see of their own results (Model layer, no Flask).

A grade is visible to a student only while a release COVERS it:
  * take the LATEST visibility setting that applies to this student
    (a setting for all students, or one made for this student only);
  * it must be RELEASED (a later HIDDEN setting hides again);
  * the grade must be finalized no later than the setting's covers_grades_finalized_through
    (so an extra attempt graded after the release stays hidden until released again).
The official grade follows the quiz grade_policy (FIRST / LATEST / BEST) and is computed
ONLY from the visible grades, so a hidden grade can never leak through the official grade."""
from dataclasses import dataclass, field

from sqlalchemy import and_, or_

from ..extensions import db
from .attempt import Answer, Grade, QuizAttempt
from .quiz import Question, QuizQuestion
from .visibility import ResultVisibilitySetting

FINAL_STATES = ("SUBMITTED", "AUTO_SUBMITTED")


@dataclass
class ResultRow:
    attempt: QuizAttempt
    grade: Grade


@dataclass
class StudentResults:
    rows: list = field(default_factory=list)   # visible attempts, ordered by attempt_number
    official: ResultRow = None                 # official grade among the visible rows
    policy: str = "FIRST"
    show_feedback: bool = False


def active_setting(quiz_id: int, student_id: int):
    """Latest visibility setting that applies to this student (or None)."""
    return (
        ResultVisibilitySetting.query
        .filter(
            ResultVisibilitySetting.quiz_id == quiz_id,
            or_(ResultVisibilitySetting.student_id.is_(None),
                ResultVisibilitySetting.student_id == student_id),
        )
        .order_by(ResultVisibilitySetting.setting_id.desc())
        .first()
    )


def release_covers(setting, grade) -> bool:
    return (
        setting is not None
        and setting.state == "RELEASED"
        and grade.finalized_at <= setting.covers_grades_finalized_through
    )


def pick_official(rows, policy):
    """FIRST = lowest attempt number, LATEST = highest, BEST = highest percentage
    (ties go to the earlier attempt)."""
    if not rows:
        return None
    if policy == "LATEST":
        return max(rows, key=lambda r: r.attempt.attempt_number)
    if policy == "BEST":
        return max(rows, key=lambda r: (float(r.grade.percentage), -r.attempt.attempt_number))
    return min(rows, key=lambda r: r.attempt.attempt_number)


def released_results(quiz, student_id: int) -> StudentResults:
    setting = active_setting(quiz.quiz_id, student_id)
    attempts = (
        QuizAttempt.query
        .filter(QuizAttempt.quiz_id == quiz.quiz_id,
                QuizAttempt.student_id == student_id,
                QuizAttempt.status.in_(FINAL_STATES))
        .order_by(QuizAttempt.attempt_number)
        .all()
    )
    rows = []
    for attempt in attempts:
        grade = Grade.query.filter_by(attempt_id=attempt.attempt_id).first()
        if grade is not None and release_covers(setting, grade):
            rows.append(ResultRow(attempt=attempt, grade=grade))
    return StudentResults(
        rows=rows,
        official=pick_official(rows, quiz.grade_policy),
        policy=quiz.grade_policy,
        show_feedback=bool(rows) and bool(setting.show_answer_feedback),
    )


def attempt_feedback(attempt):
    """Per-question feedback for one attempt: result and points only (the answer key is not shown)."""
    rows = (
        db.session.query(QuizQuestion, Question, Answer)
        .join(Question, Question.question_id == QuizQuestion.question_id)
        .outerjoin(Answer, and_(Answer.quiz_question_id == QuizQuestion.quiz_question_id,
                                Answer.attempt_id == attempt.attempt_id))
        .filter(QuizQuestion.quiz_id == attempt.quiz_id)
        .order_by(QuizQuestion.position)
        .all()
    )
    items = []
    for number, (placement, question, answer) in enumerate(rows, start=1):
        maximum = placement.points_override if placement.points_override is not None else question.points
        if answer is None:
            result, earned = "Not answered", 0.0
        elif answer.is_correct is None:
            result, earned = "Not graded", float(answer.awarded_points or 0)
        else:
            result = "Correct" if answer.is_correct else "Incorrect"
            earned = float(answer.awarded_points or 0)
        items.append({"number": number, "text": question.text, "result": result,
                      "earned": earned, "maximum": float(maximum)})
    return items
