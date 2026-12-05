"""Course + Enrollment models (Person A) - FR-04."""
from ..extensions import db
from ..utils.clock import now


class Enrollment(db.Model):
    __tablename__ = "enrollments"
    course_id = db.Column(db.Integer, db.ForeignKey("courses.course_id"), primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), primary_key=True)
    enrolled_at = db.Column(db.DateTime, nullable=False, default=now)

    student = db.relationship("User", foreign_keys=[student_id])


class Course(db.Model):
    __tablename__ = "courses"
    __table_args__ = (db.UniqueConstraint("code", "term", name="uq_course_code_term"),)

    course_id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    term = db.Column(db.String(30), nullable=False)
    instructor_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)

    instructor = db.relationship("User", foreign_keys=[instructor_id])
    enrollments = db.relationship("Enrollment", backref="course", lazy="dynamic")

    # ---- FR-04 rules ---------------------------------------------------------
    def is_enrolled(self, student_id: int) -> bool:
        return self.enrollments.filter_by(student_id=student_id).first() is not None

    def enrolled_students(self):
        return [e.student for e in self.enrollments.order_by(Enrollment.enrolled_at)]

    def enroll_by_university_ids(self, university_ids):
        """Enroll students from a list of university IDs.
        Unknown IDs (or IDs that are not students) are reported and skipped.
        Returns dict(enrolled=[...], already=[...], unknown=[...])."""
        from .user import User
        result = {"enrolled": [], "already": [], "unknown": []}
        seen = set()
        for uid in university_ids:
            uid = (uid or "").strip()
            if not uid or uid in seen:
                continue
            seen.add(uid)
            student = User.query.filter_by(university_id=uid, role="STUDENT", account_status="ACTIVE").first()
            if student is None:
                result["unknown"].append(uid)
            elif self.is_enrolled(student.user_id):
                result["already"].append(uid)
            else:
                db.session.add(Enrollment(course_id=self.course_id, student_id=student.user_id))
                result["enrolled"].append(uid)
        return result

    def remove_student(self, student_id: int) -> bool:
        """Removes the enrollment only; the student's attempts are kept (FR-04)."""
        row = self.enrollments.filter_by(student_id=student_id).first()
        if row is None:
            return False
        db.session.delete(row)
        return True
