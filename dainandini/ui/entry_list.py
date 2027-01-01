"""A list of entries with mood face, title, excerpt and date, used by search and the calendar."""
import streamlit as st

from dainandini.core.brand import face_svg
from dainandini.core.entries import entry_day, entry_mood, entry_text, entry_title
from dainandini.core.ui_safety import safe_text

# Shown when an entry has no mood
NO_MOOD = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">'
           '<path d="M12 6Q7 3 2 5V20Q7 18 12 21Q17 18 22 20V5Q17 3 12 6V21"/></svg>')


def show(entries: list, tz, key: str):
    """Show the entries. Returns the one that was clicked, if any."""
    clicked = None
    with st.container(key=f"entry_list_{key}"):
        for entry in entries:
            day, mood = entry_day(entry, tz), entry_mood(entry)
            with st.container(key=f"entry_row_{key}_{entry['id']}"):
                st.markdown(f"""
                    <div class="dn-row">{face_svg(mood) if mood else NO_MOOD}
                        <div><b>{safe_text(entry_title(entry))}</b><span>{safe_text(entry_text(entry)[:160])}</span></div>
                        <small>{f"{day.day} {day:%b}" if day else ""}</small>
                    </div>
                """, unsafe_allow_html=True)
                # An invisible button covers the row; its label is for screen readers
                if st.button(f"Open {entry_title(entry)}", key=f"{key}_{entry['id']}"):
                    clicked = entry
    return clicked
