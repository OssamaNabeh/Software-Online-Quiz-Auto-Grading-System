"""AuditRecord model - append-only (rows are never updated or deleted)."""
from ..extensions import db
from ..utils.clock import now


class AuditRecord(db.Model):
    __tablename__ = "audit_records"

    audit_id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=True)
    action = db.Column(db.String(60), nullable=False)
    target_type = db.Column(db.String(40), nullable=False)
    target_id = db.Column(db.BigInteger, nullable=True)
    occurred_at = db.Column(db.DateTime, nullable=False, default=now)
    details = db.Column(db.JSON, nullable=True)

    @classmethod
    def record(cls, actor_id, action, target_type, target_id=None, details=None):
        row = cls(actor_id=actor_id, action=action, target_type=target_type,
                  target_id=target_id, details=details)
        db.session.add(row)
        return row
