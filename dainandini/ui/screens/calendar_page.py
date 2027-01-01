"""Calendar: a month of mood faces and the chosen day's entries."""
import calendar
from datetime import date

import streamlit as st

from dainandini.core import config
from dainandini.core.brand import data_uri, face_svg
from dainandini.core.entries import entry_day, entry_mood
from dainandini.ui import dialogs, entry_list


def _move(months: int):
    """Show another month, with its first day chosen."""
    chosen = st.session_state.calendar_day
    index = chosen.year * 12 + chosen.month - 1 + months
    st.session_state.calendar_day = date(index // 12, index % 12 + 1, 1)


def _choose(day: date):
    st.session_state.calendar_day = day


def _month_faces(entries: list, chosen: date, tz) -> dict:
    """The mood to draw on each day. The newest entry with a mood counts."""
    faces = {}
    for entry in entries:
        day, mood = entry_day(entry, tz), entry_mood(entry)
        if day and (day.year, day.month) == (chosen.year, chosen.month):
            faces[day] = faces.get(day) or mood
    return faces


def render(entries: list, today: date, tz):
    state = st.session_state
    chosen = state.setdefault("calendar_day", today)

    with st.container(key="page"):
        with st.container(key="calendar_head", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
            st.markdown('<div class="dn-page"><h1>Calendar</h1></div>', unsafe_allow_html=True)
            st.button("Today", key="cal_today", on_click=_choose, args=(today,))

        with st.container(key="calendar_card"):
            with st.container(key="calendar_month", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
                st.button("", key="cal_prev", icon=":material/chevron_left:", type="tertiary", help="Previous month", on_click=_move, args=(-1,))
                st.markdown(f"## {chosen:%B %Y}")
                st.button("", key="cal_next", icon=":material/chevron_right:", type="tertiary", help="Next month", on_click=_move, args=(1,))
            _month(chosen, today, _month_faces(entries, chosen, tz))

        with st.container(key="calendar_day_head", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
            st.markdown(f"## {chosen.day} {chosen:%b %Y}")
            if not config.DEMO_MODE and chosen <= today and st.button("New reflection", key="cal_new", type="primary"):
                dialogs.leave("new", day=chosen)

        of_day = [e for e in entries if entry_day(e, tz) == chosen]
        if not of_day:
            st.markdown('<div class="dn-card dn-muted">No entries here yet.</div>', unsafe_allow_html=True)
        else:
            entry = entry_list.show(of_day, tz, key="day")
            if entry:
                dialogs.open_entry(entry)


def _month(chosen: date, today: date, faces: dict):
    """Seven columns of day buttons, Monday first."""
    css = "".join(
        f'.st-key-day_{day.day} button::after {{ content: ""; background-image: url("{data_uri(face_svg(mood))}"); }}'
        if mood else f'.st-key-day_{day.day} button::after {{ content: "•"; }}'
        for day, mood in faces.items()
    )
    if css:
        st.html(f"<style>{css}</style>")
    with st.container(key="calendar_grid"):
        names = "".join(f"<small>{name}</small>" for name in calendar.day_abbr)
        st.markdown(f'<div class="dn-weekdays">{names}</div>', unsafe_allow_html=True)
        for week in calendar.Calendar().monthdatescalendar(chosen.year, chosen.month):
            for column, day in zip(st.columns(7), week):
                if day.month == chosen.month:
                    column.button(
                        str(day.day), key=f"day_{day.day}", width="stretch", disabled=day > today,
                        type="secondary" if day == chosen else "tertiary", on_click=_choose, args=(day,),
                    )
