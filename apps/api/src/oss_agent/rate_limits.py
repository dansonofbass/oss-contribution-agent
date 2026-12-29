from datetime import UTC, datetime
from email.utils import parsedate_to_datetime


def retry_seconds(value: str | None, default: int = 60) -> int:
    if not value:
        return default
    try:
        return max(1, int(value))
    except ValueError:
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=UTC)
            return max(1, int((date - datetime.now(UTC)).total_seconds()) + 1)
        except (TypeError, ValueError, OverflowError):
            return default
