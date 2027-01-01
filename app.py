"""Dainandini's page. main.py runs this file."""
import logging
from datetime import datetime

import streamlit as st

import auth
import calendar_page
import conversation
import dialogs
import firestore_service
import insights
import journal
import perspective
import shell
from brand import APP_NAME, LOGO_FILE
from entries import newest_first
from theme import apply_theme, sync_browser
from time_utils import user_timezone

logger = logging.getLogger(__name__)

st.set_page_config(
    page_title=APP_NAME,
    page_icon=str(LOGO_FILE),
    layout="wide",
    initial_sidebar_state=278,  # width; open on computers, closed on phones
)

signed_in = st.session_state.get("authenticated") or auth.sync_google_user()
apply_theme(login_page=not signed_in)

if not firestore_service.db:
    st.warning("We can't reach your journal right now. Please refresh in a moment.")
    st.stop()

if not signed_in:
    sync_browser()
    auth.show_login_page()
    st.stop()

state = st.session_state
if "chat_history" not in state:
    conversation.start()
if "toast" in state:
    st.toast(state.pop("toast"))

tz = user_timezone()
today = datetime.now(tz).date()

try:
    entries = newest_first(firestore_service.get_journal_entries(state.user["id"]), tz)
except Exception:
    logger.exception("Could not load reflections")
    st.warning("We couldn't load your saved reflections right now. They are still stored; please refresh in a moment.")
    entries = []

shell.sidebar(entries, today, tz)
shell.top_bar()

if state.page == "insights":
    insights.render(entries, today, tz)
elif state.page == "perspective":
    perspective.render()
elif state.page == "calendar":
    calendar_page.render(entries, today, tz)
else:
    journal.render(auth.first_name(state.user), today)

dialogs.show_requested(entries, today, tz)  # last, because any screen can ask for a dialog
sync_browser()
