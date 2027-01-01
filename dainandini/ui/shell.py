"""The frame around every screen: sidebar and top bar."""
from datetime import date

import streamlit as st

from dainandini.core import config
from dainandini.core.brand import APP_NAME
from dainandini.core.entries import entry_title, grouped
from dainandini.ui import dialogs
from dainandini.ui.theme import theme_logo

PAGES = {
    "insights": ("Insights", ":material/bar_chart:"),
    "perspective": ("Perspective Shift", ":material/wand_stars:"),
    "calendar": ("Calendar", ":material/calendar_today:"),
}


def _nav_type(active: bool) -> str:
    return "secondary" if active else "tertiary"


def sidebar(entries: list, today: date, tz):
    state = st.session_state

    def clicked(button: bool) -> bool:
        """Count clicks, so the browser can close the sidebar on phones."""
        if button:
            state.sidebar_clicks = state.get("sidebar_clicks", 0) + 1
        return button

    with st.sidebar:
        st.markdown(f'<div class="dn-brand">{theme_logo(on_sidebar=True)}<span>{APP_NAME}</span></div>', unsafe_allow_html=True)
        if clicked(st.button("New reflection", key="new_btn", icon=":material/add:", width="stretch")):
            dialogs.leave("new")
        if clicked(st.button("Search reflections", key="search_btn", icon=":material/search:", width="stretch", type="tertiary")):
            state.pop("search_text", None)
            dialogs.request("search")
        for page, (label, icon) in PAGES.items():
            if clicked(st.button(label, key=f"nav_{page}", icon=icon, width="stretch", type=_nav_type(state.page == page))):
                state.page = page
                st.rerun()

        with st.container(key="history"):
            if not entries:
                st.markdown('<div class="dn-side-note">Saved reflections appear here.</div>', unsafe_allow_html=True)
            for group, items in grouped(entries, today, tz):
                st.markdown(f'<div class="dn-side-note">{group}</div>', unsafe_allow_html=True)
                for entry in items:
                    active = state.page == "journal" and (state.active_entry or {}).get("id") == entry["id"]
                    if clicked(st.button(entry_title(entry), key=f"open_{entry['id']}", icon=":material/chat_bubble:",
                                         width="stretch", type=_nav_type(active))):
                        dialogs.open_entry(entry)

        name = state.user["name"].strip() or "Account"
        letter = next((c.upper() for c in name if c.isalnum()), "•")
        st.html(f'<style>.st-key-account button::before {{ content: "{letter}"; }}</style>')
        if clicked(st.button(name, key="account", width="stretch", type="tertiary", help="Settings")):
            dialogs.request("settings")


def top_bar():
    state = st.session_state
    on_journal = state.page == "journal"
    title = entry_title(state.active_entry) if state.active_entry else "New reflection"
    with st.container(key="topbar", horizontal=True, vertical_alignment="center"):
        with st.container(key="topbar_title"):
            st.text(title if on_journal else PAGES[state.page][0])
        if config.DEMO_MODE and st.button("About this demo", key="about_demo_btn", icon=":material/info:", type="tertiary"):
            dialogs.request("why_demo")
        if st.button("Theme", key="theme_btn", icon=":material/palette:", type="tertiary"):
            dialogs.request("theme")
        if not on_journal:
            if st.button("Back to chat", key="back_btn", type="primary"):
                state.page = "journal"
                st.rerun()
            return
        if config.DEMO_MODE:
            return
        if state.active_entry and st.button("", key="delete_btn", icon=":material/delete:", type="tertiary", help="Delete reflection"):
            dialogs.request("delete", entry=state.active_entry)
        if st.button("Save reflection", key="save_btn", icon=":material/menu_book:", type="primary"):
            dialogs.open_save()
