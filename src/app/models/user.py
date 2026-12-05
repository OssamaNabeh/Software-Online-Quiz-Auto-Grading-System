"""User model (Person A) - FR-01, FR-02. Administrator/Instructor/Student share the
`users` table and are distinguished by the `role` column (single-table inheritance)."""
import hashlib
import secrets
from datetime import timedelta

from sqlalchemy.dialects import mysql
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..utils.clock import now

ROLES = ("STUDENT", "INSTRUCTOR", "ADMIN")


class User(db.Model):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum(*ROLES, name="user_role"), nullable=False)
    account_status = db.Column(
        db.Enum("ACTIVE", "DEACTIVATED", name="account_status"),
        nullable=False, default="ACTIVE",
    )
    university_id = db.Column(db.String(20), unique=True, nullable=True)
    failed_login_count = db.Column(db.SmallInteger().with_variant(mysql.TINYINT(), "mysql"), nullable=False, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)
    reset_token_hash = db.Column(db.String(255), nullable=True)
    reset_token_expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    __mapper_args__ = {"polymorphic_on": role, "polymorphic_identity": None}

    # ---- passwords -------------------------------------------------------
    def set_password(self, plain: str) -> None:
        self.password_hash = generate_password_hash(plain)

    def check_password(self, plain: str) -> bool:
        return check_password_hash(self.password_hash, plain)

    def session_fingerprint(self) -> str:
        """Changes whenever the password changes, so every older session stops being valid
        (UC-03 postcondition: old sessions ended) without needing an extra DB column."""
        return hashlib.sha256(self.password_hash.encode()).hexdigest()[:24]

    # ---- login lockout (FR-01: 5 failures -> 15 min lock) ------------------
    def is_locked(self, at=None) -> bool:
        at = at or now()
        return self.locked_until is not None and self.locked_until > at

    def register_failed_login(self, max_failures: int, lock_minutes: int, at=None) -> None:
        at = at or now()
        self.failed_login_count = (self.failed_login_count or 0) + 1
        if self.failed_login_count >= max_failures:
            self.locked_until = at + timedelta(minutes=lock_minutes)
            self.failed_login_count = 0

    def register_successful_login(self) -> None:
        self.failed_login_count = 0
        self.locked_until = None

    # ---- password reset (FR-01: one-hour, single-use link) -----------------
    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def issue_reset_token(self, minutes: int = 60) -> str:
        token = secrets.token_urlsafe(32)
        self.reset_token_hash = self._hash_token(token)
        self.reset_token_expires_at = now() + timedelta(minutes=minutes)
        return token  # plain token is returned once and never stored

    @classmethod
    def find_by_reset_token(cls, token: str):
        if not token:
            return None
        user = cls.query.filter_by(reset_token_hash=cls._hash_token(token)).first()
        if user is None or user.reset_token_expires_at is None:
            return None
        if user.reset_token_expires_at < now():
            return None
        return user

    def consume_reset_token(self, new_password: str) -> None:
        self.set_password(new_password)
        self.reset_token_hash = None
        self.reset_token_expires_at = None
        self.failed_login_count = 0
        self.locked_until = None

    @property
    def is_active(self) -> bool:
        return self.account_status == "ACTIVE"

    def __repr__(self):
        return f"<{self.role} {self.email}>"


class Administrator(User):
    __mapper_args__ = {"polymorphic_identity": "ADMIN"}


class Instructor(User):
    __mapper_args__ = {"polymorphic_identity": "INSTRUCTOR"}


class Student(User):
    __mapper_args__ = {"polymorphic_identity": "STUDENT"}

    def enrolled_course_ids(self):
        from .course import Enrollment
        return [e.course_id for e in Enrollment.query.filter_by(student_id=self.user_id)]
