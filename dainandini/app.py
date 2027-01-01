"""Dainandini's page. main.py runs this file."""
import logging
from datetime import datetime

import streamlit as st

from dainandini.core import config
from dainandini.core.brand import APP_NAME, LOGO_FILE
from dainandini.core.entries import newest_first
from dainandini.core.time_utils import user_timezone
from dainandini.services import auth, conversation, firestore_service
from dainandini.demo import content as demo
from dainandini.ui import dialogs, shell
from dainandini.ui.screens import calendar_page, insights, journal, login, perspective
from dainandini.ui.theme import apply_theme, sync_browser

logger = logging.getLogger(__name__)

st.set_page_config(
    page_title=APP_NAME,
    page_icon=str(LOGO_FILE),
    layout="wide",
    initial_sidebar_state=278,  # width; open on computers, closed on phones
)

if config.DEMO_MODE:
    st.session_state.user = demo.USER
    signed_in = True
else:
    signed_in = st.session_state.get("authenticated") or auth.sync_google_user()
apply_theme(login_page=not signed_in)

if not config.DEMO_MODE and not firestore_service.db:
    st.warning("We can't reach your journal right now. Please refresh in a moment.")
    st.stop()

if not signed_in:
    sync_browser()
    login.show_login_page()
    st.stop()

state = st.session_state
if "chat_history" not in state:
    conversation.start()
if "toast" in state:
    st.toast(state.pop("toast"))

tz = user_timezone()
today = datetime.now(tz).date()

try:
    if config.DEMO_MODE:
        entries = demo.entries(today)
    else:
        entries = newest_first(firestore_service.get_journal_entries(state.user["id"]), tz)
except Exception:
    logger.exception("Could not load reflections")
    st.warning("We couldn't load your saved reflections right now. They are still stored; please refresh in a moment.")
    entries = []

shell.sidebar(entries, today, tz)
shell.top_bar()
if config.DEMO_MODE and not (state.page == "journal" and state.chat_history):
    demo.banner()

if state.page == "insights":
    insights.render(entries, today, tz)
elif state.page == "perspective":
    perspective.render()
elif state.page == "calendar":
    calendar_page.render(entries, today, tz)
else:
    journal.render(auth.first_name(state.user), today)

if config.DEMO_MODE:
    dialogs.welcome_to_demo()
dialogs.show_requested(entries, today, tz)  # last, because any screen can ask for a dialog
sync_browser()
