"""Timezone-aware timestamp helpers (Constitution V)."""

from datetime import UTC, datetime, timedelta, timezone

import pandas as pd


def to_iso(dt: datetime) -> str:
    """ISO 8601 with offset; rejects naive datetimes."""
    if dt.utcoffset() is None:
        raise ValueError(f"naive datetime: {dt!r}")
    return dt.isoformat()


def to_utc(dt: datetime) -> datetime:
    if dt.utcoffset() is None:
        raise ValueError(f"naive datetime: {dt!r}")
    return dt.astimezone(UTC)


def from_git_timestamp(epoch: int, tz_offset: int) -> datetime:
    """Build an aware datetime from GitPython's epoch and `tz_offset` (seconds west of UTC)."""
    return datetime.fromtimestamp(epoch, timezone(timedelta(seconds=-tz_offset)))


def add_utc_twins(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Add `<col>_utc` columns next to ISO-with-offset timestamp columns."""
    out = df.copy()
    for col in columns:
        out[f"{col}_utc"] = pd.to_datetime(out[col], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return out
