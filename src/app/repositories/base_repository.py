"""Repository Pattern — Generic Base Repository (Bonus 1C).

Encapsulates common SQLAlchemy session persistence operations so domain
repositories and controllers remain decoupled from low-level storage details.
"""
from __future__ import annotations

from typing import Generic, TypeVar

from ..extensions import db

T = TypeVar("T")


class BaseRepository(Generic[T]):
    """Generic CRUD repository backed by Flask-SQLAlchemy."""

    model: type[T]

    def get_by_id(self, entity_id: int) -> T | None:
        return db.session.get(self.model, entity_id)

    def get_all(self) -> list[T]:
        return self.model.query.all()

    def add(self, entity: T) -> T:
        db.session.add(entity)
        return entity

    def delete(self, entity: T) -> None:
        db.session.delete(entity)

    def flush(self) -> None:
        db.session.flush()

    def commit(self) -> None:
        db.session.commit()

    def rollback(self) -> None:
        db.session.rollback()
