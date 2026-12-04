"""
DatabaseConnection — Singleton Pattern (CSAI 203 Lab 7 & Lab 8).

Ensures the application uses one shared database manager instance.
Supports MySQL (production/course standard) and SQLite (zero-setup local dev & pytest).
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Generator

import pymysql
import pymysql.cursors
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def utc_now() -> datetime:
    """Return current UTC time as a naive datetime (matches SQL DATETIME columns)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class DatabaseConnection:
    """Singleton database helper supporting atomic transactions."""

    _instance: DatabaseConnection | None = None

    def __new__(cls, engine: str | None = None, sqlite_path: str | None = None) -> DatabaseConnection:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._setup(engine=engine, sqlite_path=sqlite_path)
        return cls._instance

    def _setup(self, engine: str | None = None, sqlite_path: str | None = None) -> None:
        self.engine = (engine or os.getenv("DB_ENGINE", "sqlite")).lower()
        self.host = os.getenv("DB_HOST", "127.0.0.1")
        self.port = int(os.getenv("DB_PORT", "3306"))
        self.user = os.getenv("DB_USER", "root")
        self.password = os.getenv("DB_PASSWORD", "")
        self.database = os.getenv("DB_NAME", "online_quiz_db")
        self.sqlite_path = sqlite_path or os.getenv(
            "SQLITE_DB_PATH", str(BASE_DIR / "instance" / "online_quiz.db")
        )
        self._sqlite_conn: sqlite3.Connection | None = None

    @classmethod
    def reset_instance(cls) -> None:
        """Close any active connection and reset the Singleton (used in pytest)."""
        if cls._instance is not None and cls._instance._sqlite_conn is not None:
            cls._instance._sqlite_conn.close()
        cls._instance = None

    def get_connection(self) -> Any:
        if self.engine == "sqlite":
            if self._sqlite_conn is None:
                if self.sqlite_path != ":memory:":
                    Path(self.sqlite_path).parent.mkdir(parents=True, exist_ok=True)
                conn = sqlite3.connect(self.sqlite_path, check_same_thread=False)
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys = ON;")
                self._sqlite_conn = conn
            return self._sqlite_conn

        return pymysql.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            database=self.database,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )

    def _sql(self, query: str) -> str:
        return query.replace("%s", "?") if self.engine == "sqlite" else query

    @staticmethod
    def _params(params: tuple[Any, ...] | list[Any] | None) -> tuple[Any, ...]:
        if not params:
            return ()
        out: list[Any] = []
        for p in params:
            if isinstance(p, datetime):
                out.append(p.strftime("%Y-%m-%d %H:%M:%S"))
            elif isinstance(p, Decimal):
                out.append(float(p))
            elif isinstance(p, bool):
                out.append(int(p))
            else:
                out.append(p)
        return tuple(out)

    @contextmanager
    def transaction(self) -> Generator[Any, None, None]:
        """Run multiple queries atomically (used for FR-15 & FR-13 submit lock)."""
        conn = self.get_connection()
        is_mysql = self.engine != "sqlite"
        try:
            if not is_mysql:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            if is_mysql:
                conn.close()

    def execute(
        self, query: str, params: tuple[Any, ...] | list[Any] | None = None, conn: Any = None
    ) -> int:
        sql, bound = self._sql(query), self._params(params)
        if conn is not None:
            cur = conn.cursor()
            cur.execute(sql, bound)
            res = cur.lastrowid or cur.rowcount
            cur.close()
            return res

        local_conn = self.get_connection()
        is_mysql = self.engine != "sqlite"
        try:
            cur = local_conn.cursor()
            cur.execute(sql, bound)
            res = cur.lastrowid or cur.rowcount
            local_conn.commit()
            cur.close()
            return res
        except Exception:
            local_conn.rollback()
            raise
        finally:
            if is_mysql:
                local_conn.close()

    def fetchone(
        self, query: str, params: tuple[Any, ...] | list[Any] | None = None, conn: Any = None
    ) -> dict[str, Any] | None:
        sql, bound = self._sql(query), self._params(params)
        if conn is not None:
            cur = conn.cursor()
            cur.execute(sql, bound)
            row = cur.fetchone()
            cur.close()
            return dict(row) if row is not None else None

        local_conn = self.get_connection()
        is_mysql = self.engine != "sqlite"
        try:
            cur = local_conn.cursor()
            cur.execute(sql, bound)
            row = cur.fetchone()
            cur.close()
            return dict(row) if row is not None else None
        finally:
            if is_mysql:
                local_conn.close()

    def fetchall(
        self, query: str, params: tuple[Any, ...] | list[Any] | None = None, conn: Any = None
    ) -> list[dict[str, Any]]:
        sql, bound = self._sql(query), self._params(params)
        if conn is not None:
            cur = conn.cursor()
            cur.execute(sql, bound)
            rows = cur.fetchall()
            cur.close()
            return [dict(r) for r in rows]

        local_conn = self.get_connection()
        is_mysql = self.engine != "sqlite"
        try:
            cur = local_conn.cursor()
            cur.execute(sql, bound)
            rows = cur.fetchall()
            cur.close()
            return [dict(r) for r in rows]
        finally:
            if is_mysql:
                local_conn.close()

    def init_sqlite_schema(self) -> None:
        """Create all tables in SQLite from schema_sqlite.sql."""
        schema_file = Path(__file__).resolve().parent.parent / "database" / "schema_sqlite.sql"
        conn = self.get_connection()
        conn.executescript(schema_file.read_text(encoding="utf-8"))
        conn.commit()
