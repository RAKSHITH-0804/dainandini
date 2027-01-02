"""Dialogs, and the check before leaving an unsaved conversation.

Streamlit shows one dialog at a time, and a dialog can't open another one. So
buttons call `request()`, and app.py opens the requested dialog at the end of the run.
"""
import logging
from datetime import date

import streamlit as st

from dainandini.core import config
from dainandini.core.brand import MOODS
from dainandini.core.entries import entry_day, entry_title, search
from dainandini.services import conversation, firestore_service
from dainandini.demo import content as demo
from dainandini.ui import entry_list
from dainandini.ui.screens import login
from dainandini.ui.theme import theme_colors, theme_dialog

logger = logging.getLogger(__name__)

MAX_RESULTS = 30


def request(name: str, **details):
    st.session_state.dialog = (name, details)


def show_requested(entries: list, today: date, tz):
    """Open the dialog asked for during this run, if any."""
    name, details = st.session_state.pop("dialog", (None, {}))
    if name == "save":
        save_dialog(today, tz)
    elif name == "search":
        search_dialog(entries, tz)
    elif name:
        {"theme": theme_dialog, "settings": settings_dialog, "delete": delete_dialog,
         "delete_all": delete_all_dialog, "leave": leave_dialog, "why_demo": why_demo_dialog}[name](**details)


def _user_id() -> str:
    return st.session_state.user["id"]


# --- Leaving a conversation ---

def leave(action: str, **details):
    """Open an entry, start a new one or sign out. Asks first if messages are unsaved."""
    if st.session_state.dirty:
        request("leave", action=action, **details)
    else:
        _go(action, **details)


def _go(action: str, **details):
    if action == "sign_out":
        login.logout_user()
    conversation.start(**details)
    st.rerun()


@st.dialog("Leave this reflection?")
def leave_dialog(action: str, **details):
    st.write("Your unsaved messages will be discarded.")
    with st.container(horizontal=True):
        if st.button("Keep writing", key="leave_cancel_btn"):
            st.rerun()
        if st.button("Discard", key="leave_confirm_btn", type="tertiary"):
            _go(action, **details)


def open_entry(entry: dict):
    """Show a saved entry. If it is already open, go back to it and keep unsaved messages."""
    state = st.session_state
    if (state.active_entry or {}).get("id") == entry["id"]:
        state.page = "journal"
        st.rerun()
    leave("open", entry=entry)


@st.dialog("Search reflections")
def search_dialog(entries: list, tz):
    if config.DEMO_MODE:
        query = st.pills("Sample searches", demo.SAMPLE_SEARCHES, key="search_sample") or ""
    else:
        query = st.text_input("Search", key="search_text", label_visibility="collapsed",
                              placeholder="Search titles, text or places, then press Enter")
    found = search(entries, query)
    if not found:
        st.caption("Nothing found." if entries else "Saved reflections will appear here.")
        return
    entry = entry_list.show(found[:MAX_RESULTS], tz, key="found")
    if len(found) > MAX_RESULTS:
        st.caption(f"Showing the newest {MAX_RESULTS} of {len(found)}. Add a word to narrow it down.")
    if entry:
        open_entry(entry)
        st.rerun()  # the entry has unsaved messages in its way: show that question instead


# --- Saving and deleting ---

@st.dialog("Save reflection")
def save_dialog(today: date, tz):
    state = st.session_state
    active = state.active_entry or {}
    first_message = next((m["content"] for m in state.chat_history if m["role"] == "user"), "")
    default_title = active.get("title") or " ".join(first_message.split())[:55]
    default_day = (entry_day(active, tz) if active else state.new_entry_day) or today

    title = st.text_input("Title", value=default_title, max_chars=100, key="save_title")
    place = st.text_input("Place (optional)", value=active.get("place") or "", max_chars=100, key="save_place")
    day = st.date_input("Date", value=min(default_day, today), max_value=today, format="DD/MM/YYYY", key="save_date")

    st.write("How did you feel? (optional)")
    if "save_mood" not in state:
        state.save_mood = active.get("mood")
    with st.container(key="moods"):
        for column, (mood, name) in zip(st.columns(5), MOODS.items()):
            chosen = state.save_mood == mood
            if column.button(name, key=f"mood_{mood}", width="stretch", type="primary" if chosen else "secondary"):
                state.save_mood = None if chosen else mood
                st.rerun(scope="fragment")

    if st.button("Save reflection", key="save_confirm_btn", type="primary", width="stretch"):
        if not day:
            st.warning("Choose a date first.")
            return
        with st.spinner("Saving your reflection…"):
            try:
                analyzed = conversation.save(
                    _user_id(), title.strip() or f"{day.day} {day:%B %Y}", place.strip(), day, state.save_mood
                )
            except Exception:
                logger.exception("Save reflection error")
                st.warning("We couldn't save your reflection. Your conversation is still here; please try again.")
                return
        state.toast = "Reflection saved" if analyzed else (
            "Reflection saved without AI insights. Save it again later to add them."
        )
        st.rerun()


def open_save():
    """Open the save dialog if there is something to save."""
    state = st.session_state
    if not any(m["role"] == "user" for m in state.chat_history):
        st.toast("Send a message before saving.")
        return
    state.pop("save_mood", None)
    request("save")


@st.dialog("Delete reflection?")
def delete_dialog(entry: dict):
    st.text(f"“{entry_title(entry)}” will be deleted. This can't be undone.")
    with st.container(horizontal=True, horizontal_alignment="right", key="delete_actions"):
        if st.button("Cancel", key="delete_cancel_btn"):
            st.rerun()
        if st.button("Delete", key="delete_confirm_btn", type="primary"):
            try:
                firestore_service.delete_journal_entry(_user_id(), entry["id"])
            except Exception:
                logger.exception("Delete reflection error")
                st.warning("We couldn't delete this reflection. Please try again in a moment.")
                return
            if (st.session_state.active_entry or {}).get("id") == entry["id"]:
                conversation.start()
            st.session_state.toast = "Reflection deleted"
            st.rerun()


# --- Settings ---

@st.dialog("Settings")
def settings_dialog():
    user = st.session_state.user
    st.text(f"{user['name']}\n{user['email']}")
    if st.button(f"Journal theme · {theme_colors()['name']}", key="settings_theme_btn", icon=":material/palette:"):
        request("theme")
        st.rerun()
    if config.DEMO_MODE:
        st.markdown("#### About this demo")
        st.markdown(demo.ABOUT)
        return
    st.markdown("#### Privacy and data")
    st.markdown(login.PRIVACY_TEXT)
    with st.container(horizontal=True, key="settings_actions"):
        if st.button("Sign out", key="sign_out_btn"):
            if st.session_state.dirty:
                request("leave", action="sign_out")
                st.rerun()
            login.logout_user()
        if st.button("Delete all my data", key="delete_all_btn", type="tertiary"):
            request("delete_all")
            st.rerun()


@st.dialog("Delete all your data?")
def delete_all_dialog():
    st.write("This permanently deletes every saved reflection. It can't be undone.")
    typed = st.text_input("Type DELETE to confirm", key="delete_all_text")
    with st.container(key="delete_all_actions"):
        confirmed = st.button("Delete everything", key="delete_all_confirm_btn", type="primary", width="stretch")
    if confirmed:
        if typed.strip() != "DELETE":
            st.warning("Type DELETE in capital letters to confirm.")
            return
        try:
            firestore_service.delete_all_entries(_user_id())
        except Exception:
            logger.exception("Delete all data error")
            st.warning("We couldn't delete everything. Please try again in a moment.")
            return
        conversation.start()
        for leftover in ("digest", "shift"):
            st.session_state.pop(leftover, None)
        st.session_state.toast = "All your reflections were deleted"
        st.rerun()


# --- Public demo ---

def welcome_to_demo():
    """Explain the demo once per visit. The top bar has a button to read it again."""
    if "demo_explained" not in st.session_state:
        st.session_state.demo_explained = True
        request("why_demo")


@st.dialog(demo.WHY_TITLE)
def why_demo_dialog():
    st.markdown(demo.WHY)
    st.link_button("Watch full demo", demo.VIDEO, icon=":material/play_circle:", width="stretch")
    with st.container(horizontal=True, key="why_demo_links"):
        st.link_button("GitHub", demo.GITHUB, icon=":material/code:")
        st.link_button("LinkedIn", demo.LINKEDIN, icon=":material/person:")
    if st.button("View demo", key="view_demo_btn", type="primary", width="stretch"):
        st.rerun()
