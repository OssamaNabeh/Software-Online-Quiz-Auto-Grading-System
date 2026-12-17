"""The server clock is the ONLY time source (SRS A-5). Naive UTC datetimes."""
from datetime import datetime, timezone


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
