"""User & Audit Repositories (Bonus 1C)."""
from __future__ import annotations

from ..models.audit import AuditRecord
from ..models.user import User
from .base_repository import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    def get_by_email(self, email: str) -> User | None:
        return User.query.filter_by(email=email.strip().lower()).first()

    def list_active_instructors(self) -> list[User]:
        return (
            User.query.filter_by(role="INSTRUCTOR", account_status="ACTIVE")
            .order_by(User.full_name)
            .all()
        )

    def count_all(self) -> int:
        return User.query.count()

    def count_by_role(self, role: str) -> int:
        return User.query.filter_by(role=role).count()


class AuditRepository(BaseRepository[AuditRecord]):
    model = AuditRecord

    def list_recent(self, limit: int = 15) -> list[AuditRecord]:
        return AuditRecord.query.order_by(AuditRecord.audit_id.desc()).limit(limit).all()

    def list_by_action(self, action: str | None = None, limit: int = 200) -> list[AuditRecord]:
        query = AuditRecord.query
        if action:
            query = query.filter(AuditRecord.action == action)
        return query.order_by(AuditRecord.audit_id.desc()).limit(limit).all()
