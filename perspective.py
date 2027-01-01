"""Perspective Shift: a gentle second look at a difficult thought."""
import streamlit as st

import gemini_service
from gemini_service import AIServiceError
from ui_safety import safe_multiline


def render():
    state = st.session_state
    with st.container(key="page_narrow"):
        st.markdown('<div class="dn-page"><h1>Perspective Shift</h1></div>', unsafe_allow_html=True)
        with st.container(key="shift_card"):
            st.markdown("## What’s been bothering you?")
            thought = st.text_area(
                "A thought", key="shift_thought", height=116, label_visibility="collapsed",
                placeholder="I keep comparing my progress to others…",
            )
            if st.button("Explore another angle", key="shift_btn", icon=":material/wand_stars:", type="primary"):
                if thought.strip():
                    with st.spinner("Looking for another angle…"):
                        try:
                            state.shift = (thought.strip(), gemini_service.suggest_perspective(thought))
                        except AIServiceError as e:
                            state.shift = None
                            st.warning(str(e))
                else:
                    st.info("Write a thought first.")
            if state.get("shift"):
                asked, reply = state.shift
                with st.container(key="shift_note"):
                    st.markdown(f'<div class="dn-note">{safe_multiline(reply)}</div>', unsafe_allow_html=True)
                    if st.button("Add to journal", key="shift_add_btn", type="tertiary"):
                        state.draft = f"{asked}\n\n{reply}"
                        state.page = "journal"
                        st.rerun()
            st.caption("Replies come from Gemini and are for reflection only. This isn't medical advice.")
