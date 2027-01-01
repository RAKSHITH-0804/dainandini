"""Streaks and moods, counted by the day each entry is about."""
from datetime import date, timedelta
from typing import Dict, List, Optional, Set, Tuple

from dainandini.core.entries import Entry, entry_day, entry_mood


def streaks(days: Set[date], today: date) -> Tuple[int, int]:
    """Current and best run of consecutive days. Today may still be missing from the current one."""
    one = timedelta(days=1)

    def run_ending(day: date) -> int:
        length = 0
        while day - length * one in days:
            length += 1
        return length

    current = run_ending(today) or run_ending(today - one)
    best = max((run_ending(day) for day in days if day + one not in days), default=0)
    return current, best


def average_mood(entries: List[Entry]) -> Optional[float]:
    moods = [mood for mood in map(entry_mood, entries) if mood]
    return sum(moods) / len(moods) if moods else None


def mood_by_day(entries: List[Entry], tz) -> Dict[date, float]:
    """Average mood of each day that has one."""
    by_day: Dict[date, List[int]] = {}
    for entry in entries:
        day, mood = entry_day(entry, tz), entry_mood(entry)
        if day and mood:
            by_day.setdefault(day, []).append(mood)
    return {day: sum(moods) / len(moods) for day, moods in by_day.items()}
