"""FR-10 rule: server-computed quiz status for a student (Model layer, no Flask).

Statuses: Upcoming, Available, In progress, Completed, Closed, Attempt used.
`can_start` is True only when the status is Available (eligibility, Rules A/B).
Person C's start-attempt transaction must re-check eligibility itself: this value is
only a presentation hint, the server decides again on POST (never trust the dashboard)."""
from dataclasses import dataclass

from .attempt import AttemptAuthorization, QuizAttempt

UPCOMING, AVAILABLE, IN_PROGRESS = "Upcoming", "Available", "In progress"
COMPLETED, CLOSED, ATTEMPT_USED = "Completed", "Closed", "Attempt used"
FINAL_STATES = ("SUBMITTED", "AUTO_SUBMITTED")


@dataclass
class QuizStatus:
    label: str
    can_start: bool
    can_resume: bool = False
    attempts_made: int = 0


def has_valid_authorization(quiz, student_id, at) -> bool:
    """Unused, not revoked, and not past its optional expiry (SRS A-8)."""
    auths = AttemptAuthorization.query.filter_by(
        quiz_id=quiz.quiz_id, student_id=student_id, status="UNUSED").all()
    for a in auths:
        if a.expires_at is None:
            if quiz.opens_at <= at <= quiz.closes_at:
                return True
        elif at <= a.expires_at:
            return True  # may start until expiry even after the quiz closes (A-8)
    return False


def quiz_status_for(quiz, student_id, at) -> QuizStatus:
    attempts = QuizAttempt.query.filter_by(quiz_id=quiz.quiz_id, student_id=student_id).all()
    made = len(attempts)

    running = [a for a in attempts if a.status == "IN_PROGRESS" and at < a.deadline_at]
    if running:
        return QuizStatus(IN_PROGRESS, can_start=False, can_resume=True, attempts_made=made)

    if made == 0:
        if at < quiz.opens_at:
            return QuizStatus(UPCOMING, False, attempts_made=0)
        if at <= quiz.closes_at:
            return QuizStatus(AVAILABLE, True, attempts_made=0)
        return QuizStatus(CLOSED, False, attempts_made=0)

    # at least one attempt exists (finalized, or expired and waiting for auto-submit)
    if has_valid_authorization(quiz, student_id, at):
        return QuizStatus(AVAILABLE, True, attempts_made=made)
    if at <= quiz.closes_at:
        return QuizStatus(ATTEMPT_USED, False, attempts_made=made)
    return QuizStatus(COMPLETED, False, attempts_made=made)
