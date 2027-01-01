"""Small helpers for reading saved entries, including ones from older versions."""
from datetime import date, timedelta, tzinfo
from typing import Any, Dict, List, Optional, Tuple

from dainandini.core.time_utils import to_local

Entry = Dict[str, Any]


def entry_day(entry: Entry, tz: tzinfo) -> Optional[date]:
    """The day an entry is about. Older entries have no chosen date, so use when they were saved."""
    try:
        return date.fromisoformat(entry.get("entry_date") or "")
    except (TypeError, ValueError):
        local = to_local(entry.get("created_at"), tz)
        return local.date() if local else None


def entry_mood(entry: Entry) -> Optional[int]:
    """Mood from 1 to 5: the user's own choice, else the AI score (1 to 10) halved and rounded up."""
    mood = entry.get("mood")
    if isinstance(mood, int) and 1 <= mood <= 5:
        return mood
    score = entry.get("mood_score")
    if isinstance(score, (int, float)) and 1 <= score <= 10:
        return int(-(-score // 2))
    return None


def entry_title(entry: Entry) -> str:
    return entry.get("title") or "Reflection"


def entry_text(entry: Entry) -> str:
    """What the user wrote, without the AI's replies."""
    written = [m.get("content") or "" for m in entry.get("chat_transcript") or [] if m.get("role") == "user"]
    return "\n".join(written) or entry.get("summary") or entry.get("content") or ""


def newest_first(entries: List[Entry], tz: tzinfo) -> List[Entry]:
    """Sort by the entry's day. Firestore's own order breaks ties within a day."""
    return sorted(entries, key=lambda e: entry_day(e, tz) or date.min, reverse=True)


def grouped(entries: List[Entry], today: date, tz: tzinfo) -> List[Tuple[str, List[Entry]]]:
    """History groups for the sidebar. Empty groups are left out."""
    groups: Dict[str, List[Entry]] = {"Today": [], "Previous 7 days": [], "Older": []}
    for entry in entries:
        day = entry_day(entry, tz)
        if day and day >= today:
            groups["Today"].append(entry)
        elif day and day >= today - timedelta(days=7):
            groups["Previous 7 days"].append(entry)
        else:
            groups["Older"].append(entry)
    return [(name, items) for name, items in groups.items() if items]


def search(entries: List[Entry], query: str) -> List[Entry]:
    """Entries whose title, text or place contains every word of the query."""
    words = query.casefold().split()
    return [e for e in entries if all(
        word in " ".join([entry_title(e), entry_text(e), e.get("place") or e.get("location_tag") or ""]).casefold()
        for word in words
    )]
