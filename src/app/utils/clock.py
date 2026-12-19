"""Singleton Pattern — Authoritative Server Clock (SRS A-5, Bonus 1D).

Guarantees a single shared UTC clock instance across all controllers, models,
and background jobs, eliminating drift and enabling deterministic time control
during automated tests without scattering mutable module globals.
"""
from __future__ import annotations

import threading
from datetime import datetime, timezone


class ServerClock:
    """Thread-safe Singleton providing naive UTC server timestamps."""

    _instance: ServerClock | None = None
    _lock = threading.Lock()

    def __new__(cls) -> ServerClock:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._frozen_time = None
        return cls._instance

    def now(self) -> datetime:
        """Return the current naive UTC datetime (or the frozen test timestamp)."""
        if self._frozen_time is not None:
            return self._frozen_time
        return datetime.now(timezone.utc).replace(tzinfo=None)

    def freeze(self, fixed_dt: datetime) -> None:
        """Freeze the singleton clock at a fixed naive UTC datetime (for tests)."""
        self._frozen_time = fixed_dt.replace(tzinfo=None)

    def reset(self) -> None:
        """Restore live UTC system time."""
        self._frozen_time = None


def now() -> datetime:
    """Convenience accessor delegating to the ServerClock Singleton."""
    return ServerClock().now()
