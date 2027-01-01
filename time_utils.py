"""Dates and times in the user's own time zone."""
from datetime import date, datetime, time, timezone, tzinfo
from typing import Any, Optional
from zoneinfo import ZoneInfo

import streamlit as st

DEFAULT_TIMEZONE = "Asia/Kolkata"


def user_timezone() -> tzinfo:
    """The browser's time zone, or India's when the browser doesn't give a valid one."""
    try:
        return ZoneInfo(st.context.timezone or DEFAULT_TIMEZONE)
    except (KeyError, ValueError, TypeError, OSError):
        return ZoneInfo(DEFAULT_TIMEZONE)


def to_local(value: Any, tz: tzinfo) -> Optional[datetime]:
    """Convert a stored date to the user's time zone, or None if it can't be read.

    Firestore stores UTC, so a time without a zone is treated as UTC. A plain
    date has no time to convert and stays on the same day.
    """
    if isinstance(value, str):
        text = value.strip()
        try:
            value = date.fromisoformat(text) if len(text) == 10 else datetime.fromisoformat(text)
        except ValueError:
            return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(tz)
    if isinstance(value, date):
        return datetime.combine(value, time(), tzinfo=tz)
    return None
