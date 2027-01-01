"""The journal screen: an empty page with a greeting, or the conversation."""
from datetime import date

import streamlit as st

from dainandini.core import config
from dainandini.core.ui_safety import safe_text
from dainandini.services import conversation
from dainandini.services.conversation import AUDIO_TYPES, MAX_TOTAL_MB, PHOTO_TYPES
from dainandini.demo import content as demo
from dainandini.ui import dialogs, helplines
from dainandini.ui.theme import theme_logo

SUGGESTIONS = [
    ("How was my day?", ":material/light_mode:", "Today I felt "),
    ("Something I'm grateful for", ":material/favorite:", "I'm grateful for "),
    ("A thought bothering me", ":material/chat_bubble:", "I keep thinking about "),
]
LIMITS = f"Up to 20MB per file and {MAX_TOTAL_MB}MB per message"


def _composer(placeholder: str, large: bool = False):
    """The message box: large on the empty page, one growing line in a conversation."""
    if config.DEMO_MODE:
        if large:
            st.chat_input("Writing is off in this demo", key="demo_message", height=90, disabled=True)
        else:
            with st.bottom:
                demo.note()
        return
    state = st.session_state
    if state.get("attachment_error"):
        st.warning(state.pop("attachment_error"))
    if "draft" in state:
        state.message = state.pop("draft")
    sent = st.chat_input(
        placeholder, key="message", height=90 if large else "content", accept_file="multiple", accept_audio=True,
        file_type=PHOTO_TYPES + AUDIO_TYPES,
    )
    if sent:
        conversation.add_message(sent.text or "", [*sent.files, *([sent.audio] if sent.audio else [])])
        st.rerun()


def _use_suggestion(text: str):
    st.session_state.draft = text


def _welcome(first_name: str, today: date):
    with st.container(key="welcome"):
        st.markdown(f"""
            <div class="dn-welcome">{theme_logo()}
                <div class="dn-date">{today:%A} {today.day} {today:%B}</div>
                <h1>What’s on your mind, <em>{safe_text(first_name)}?</em></h1>
            </div>
        """, unsafe_allow_html=True)
        _composer("Tell me about your day…", large=True)
        with st.container(key="chips", horizontal=True, horizontal_alignment="center"):
            for i, (label, icon, text) in enumerate(SUGGESTIONS):
                if not config.DEMO_MODE:
                    st.button(label, key=f"chip_{i}", icon=icon, on_click=_use_suggestion, args=(text,))
                elif st.button(label, key=f"chip_{i}", icon=icon, help="Open a sample entry"):
                    dialogs.open_entry(demo.entry_for_chip(i, today))
    limits = "" if config.DEMO_MODE else f"{LIMITS} · "
    st.markdown(f'<div class="dn-footer">{limits}For reflection only, not medical advice.</div>', unsafe_allow_html=True)
    helplines.show_line()


def _show_files(files: list):
    photos = [data for data, _, is_voice in files if not is_voice]
    with st.container(horizontal=True, key=f"media_{id(files)}"):
        for data in photos:
            try:
                st.image(data, width=110)
            except Exception:
                st.caption("📎 Photo (preview unavailable)")
    for data, mime, is_voice in files:
        if is_voice:
            st.audio(data, format=mime)


def _show_message(message: dict):
    user = message["role"] == "user"
    with st.chat_message("user" if user else "assistant", avatar=None if user else theme_logo()):
        if config.DEMO_MODE and not user:
            st.markdown(demo.SAMPLE, unsafe_allow_html=True)
        st.markdown(message["content"].replace("\n", "  \n"))
        if message.get("files"):
            _show_files(message["files"])


def _thread():
    state = st.session_state
    with st.container(key="thread"):
        for message in state.chat_history:
            _show_message(message)
        if state.awaiting_reply:
            with st.chat_message("assistant", avatar=theme_logo()):
                st.markdown("*Thinking…*")
                conversation.write_reply()
            st.rerun()
        if state.chat_error:
            st.warning(f"{state.chat_error} Your message is still here.")
            helplines.show_box()
            with st.container(horizontal=True):
                retry = st.button("Try again", key="chat_retry_btn", icon=":material/refresh:")
                without_files = conversation.has_unanswered_files() and st.button(
                    "Send without attachments", key="chat_drop_files_btn", type="tertiary")
            if without_files:
                conversation.drop_unanswered_files()
            if retry or without_files:
                state.awaiting_reply = True
                state.chat_error = None
                st.rerun()
    _composer("Write a reply…")  # outside any container, so Streamlit keeps it at the bottom
    with st.bottom:
        helplines.show_line()


def render(first_name: str, today: date):
    if st.session_state.chat_history:
        _thread()
    else:
        _welcome(first_name, today)
