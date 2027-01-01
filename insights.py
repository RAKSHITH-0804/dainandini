"""Insights: streaks, moods, themes and the weekly digest."""
from collections import Counter
from datetime import date, timedelta

import streamlit as st

import gemini_service
from analytics import average_mood, mood_by_day, streaks
from entries import entry_day
from gemini_service import AIServiceError
from ui_safety import safe_text


def _card(title: str, value: str) -> str:
    return f'<div class="dn-card"><small>{title}</small><strong>{value}</strong></div>'


def _mood_chart(entries: list, today: date, tz) -> str:
    moods = mood_by_day(entries, tz)
    bars = ""
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        mood = moods.get(day)
        label = f"{mood:.1f}".removesuffix(".0") if mood else "–"
        bars += f'<div>{label}<span style="height:{round((mood or 0) * 26)}px"></span><small>{day:%a}</small></div>'
    return f'<div class="dn-card"><h2>Mood over the last week</h2><div class="dn-bars">{bars}</div></div>'


def _themes(entries: list) -> str:
    counts = Counter(tag.strip().title() for e in entries for tag in e.get("theme_tags") or [] if tag.strip())
    rows = "".join(f"<div><span>{safe_text(name)}</span><b>{n}</b></div>" for name, n in counts.most_common(5))
    rows = rows or '<p class="dn-muted">No themes yet.</p>'
    return (f'<div class="dn-card"><h2>Recurring themes</h2><div class="dn-themes">{rows}</div>'
            f'<small>Found by Gemini in your saved entries</small></div>')


def render(entries: list, today: date, tz):
    days = {day for day in (entry_day(e, tz) for e in entries) if day}
    current, best = streaks(days, today)
    average = average_mood(entries)
    cards = [
        _card("Current streak", f"{current} day{'s' * (current != 1)}"),
        _card("Best streak", f"{best} day{'s' * (best != 1)}"),
        _card("Entries", str(len(entries))),
        _card("Average mood", f"{average:.1f} / 5" if average else "–"),
    ]
    with st.container(key="page"):
        st.markdown(f"""
            <div class="dn-page"><h1>Insights</h1>
            <p class="dn-muted">Moods go from 1 (Awful) to 5 (Great). If you didn’t choose one, Gemini’s estimate is used.</p>
            <div class="dn-stats">{"".join(cards)}</div>
            <div class="dn-two">{_mood_chart(entries, today, tz)}{_themes(entries)}</div></div>
        """, unsafe_allow_html=True)
        _digest(entries, today, tz)


def _digest(entries: list, today: date, tz):
    state = st.session_state
    week = [{**e, "created_at": entry_day(e, tz)} for e in entries
            if (day := entry_day(e, tz)) and today - timedelta(days=6) <= day <= today]
    with st.container(key="digest"):
        st.markdown("## Weekly digest")
        st.markdown(f"You wrote {len(week)} {'entry' if len(week) == 1 else 'entries'} in the last seven days.")
        if st.button("Generate digest", key="digest_btn", type="primary", disabled=not week):
            with st.spinner("Writing your digest…"):
                try:
                    state.digest = gemini_service.generate_weekly_digest(week)
                except AIServiceError as e:
                    state.digest = None
                    st.warning(str(e))
        if state.get("digest"):
            # Plain Markdown: Streamlit escapes any HTML in the AI text
            st.markdown(state.digest)
