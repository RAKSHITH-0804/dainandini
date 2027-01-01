import logging
import re
from datetime import datetime, timedelta, timezone

import streamlit as st

import analytics
import auth
import firestore_service
import gemini_service
from gemini_service import AIServiceError
from brand import LOGO_FILE
from theme import apply_theme, current_theme, remember_theme, theme_dialog
from time_utils import to_local, user_timezone
from ui_safety import safe_image_url, safe_multiline, safe_text

logger = logging.getLogger(__name__)

MAX_FILES = 10  # photos, and the same number of voice notes
MAX_TOTAL_MB = 60  # all attachments of one message; Gemini accepts about 100MB per request

st.set_page_config(
    page_title="Dainandini",
    page_icon=str(LOGO_FILE),
    layout="wide",
    initial_sidebar_state=278,  # width; open on computers, closed on phones
)

signed_in = st.session_state.get("authenticated") or auth.sync_google_user()
apply_theme(login_page=not signed_in)
remember_theme()

if not firestore_service.db:
    st.markdown("""
        <div class="dn-splash">
            <div class="dn-brand">Dainandini</div>
            <div class="dn-muted">We can't reach your journal right now. Please refresh in a moment.</div>
        </div>
    """, unsafe_allow_html=True)
    st.stop()

if not signed_in:
    auth.show_login_page()
    st.stop()

# --- Signed-in user ---
user = st.session_state.user
user_id = user["id"]
user_email = user["email"]
user_name = user["name"]

def extract_first_name(full_name: str, email: str = "") -> str:
    if not full_name:
        return email.split("@")[0].capitalize() if email else "friend"
    parts = full_name.strip().split()
    honorifics = {"dr", "dr.", "mr", "mr.", "mrs", "mrs.", "ms", "ms.", "prof", "prof."}
    for part in parts:
        clean_part = part.strip()
        if clean_part.lower() not in honorifics and clean_part:
            return clean_part
    return parts[0] if parts else "friend"

first_name = extract_first_name(user_name, user_email)

def reset_conversation():
    """Clear the current chat so the next one starts empty."""
    st.session_state.chat_session = None
    st.session_state.chat_history = []
    st.session_state.active_entry = None
    st.session_state.chat_error = None
    st.session_state.sent_audio = False
    st.session_state.sent_image = False
    st.session_state.uploader_key = st.session_state.get("uploader_key", 0) + 1
    st.session_state.conversation = st.session_state.get("conversation", 0) + 1

if "conversation" not in st.session_state:
    reset_conversation()

def load_transcript(entry: dict) -> list:
    """Messages of a saved reflection. Older entries only have plain text."""
    transcript = entry.get("chat_transcript")
    if transcript:
        return [{"role": m["role"], "content": m["content"]} for m in transcript]

    messages = []
    for part in re.split(r'(?=(?:User|AI):\s)', entry.get("content") or ""):
        part = part.strip()
        if part.startswith("User:"):
            messages.append({"role": "user", "content": part[len("User:"):].strip()})
        elif part:
            messages.append({"role": "model", "content": part.removeprefix("AI:").strip()})
    return messages or [{"role": "model", "content": entry.get("summary") or "Reflection loaded."}]

def open_reflection(entry: dict):
    """Continue a saved reflection. The new Gemini chat is created from its history."""
    reset_conversation()
    st.session_state.chat_history = load_transcript(entry)
    st.session_state.active_entry = entry

def attachment_problem(photos: list, voice_notes: list) -> str:
    """Why these attachments can't be sent, or "" if they can."""
    if len(photos) > MAX_FILES or len(voice_notes) > MAX_FILES:
        return f"Please attach at most {MAX_FILES} photos and {MAX_FILES} voice notes."
    if sum(f.size for f in photos + voice_notes) > MAX_TOTAL_MB * 1024 * 1024:
        return f"Your attachments are larger than {MAX_TOTAL_MB}MB in total. Please remove some."
    return ""

@st.dialog("Delete all your data?")
def confirm_delete_all():
    st.write("This permanently deletes every saved reflection. It can't be undone.")
    typed = st.text_input("Type DELETE to confirm", key="delete_all_text")
    if st.button("Delete everything", key="delete_all_confirm_btn", type="primary", width="stretch"):
        if typed.strip() != "DELETE":
            st.warning("Type DELETE in capital letters to confirm.")
            return
        try:
            firestore_service.delete_all_entries(user_id)
        except Exception:
            logger.exception("Delete all data error")
            st.error("We couldn't delete everything. Please try again in a moment.")
            return
        reset_conversation()
        st.toast("All your reflections were deleted.")
        st.rerun()

@st.dialog("Delete this reflection?")
def confirm_delete(entry: dict):
    st.write("This can't be undone.")
    st.text(entry.get("title") or "Reflection")
    col_yes, col_no = st.columns(2)
    if col_no.button("Keep it", key="delete_cancel_btn", width="stretch"):
        st.rerun()
    if col_yes.button("Delete", key="delete_confirm_btn", type="primary", width="stretch"):
        try:
            firestore_service.delete_journal_entry(user_id, entry["id"])
        except Exception:
            logger.exception("Delete reflection error")
            st.error("We couldn't delete this reflection. Please try again in a moment.")
            return
        if (st.session_state.get("active_entry") or {}).get("id") == entry["id"]:
            reset_conversation()
        st.rerun()

# --- Saved reflections ---
try:
    entries = firestore_service.get_journal_entries(user_id)
except Exception:
    logger.exception("Could not load reflections")
    st.warning("We couldn't load your saved reflections right now. They are still stored; please refresh in a moment.")
    entries = []
user_tz = user_timezone()
total_entries = len(entries)
curr_streak, max_streak = analytics.calculate_journal_streaks(entries, user_tz)

# --- Sidebar ---
pending_delete = None
with st.sidebar:
    if st.button("＋ New reflection", key="gemini_new_entry_btn", width="stretch"):
        reset_conversation()
        st.rerun()

    st.markdown('<div class="dn-section">RECENT REFLECTIONS</div>', unsafe_allow_html=True)
    with st.container(height=300, border=False, key="history"):
        if not entries:
            st.markdown('<div class="dn-muted">Your saved reflections will appear here.</div>', unsafe_allow_html=True)
        for entry in entries:
            local_date = to_local(entry.get("created_at"), user_tz)
            date_str = local_date.strftime("%b %d") if local_date else "Unknown date"
            details = f"{date_str} • {entry.get('mood_category', '–')} {entry.get('mood_score', '–')}/10\n{entry.get('summary', '')}"

            col_open, col_delete = st.columns([5, 1], vertical_alignment="center")
            if col_open.button(f"📝 {entry.get('title') or 'Reflection'}", key=f"open_chat_{entry['id']}", width="stretch", help=details):
                open_reflection(entry)
                st.rerun()
            if col_delete.button("🗑️", key=f"sb_del_{entry['id']}", type="tertiary", help="Delete reflection"):
                pending_delete = entry

    with st.expander("💡 Perspective Shift"):
        thought = st.text_area(
            "Write a difficult thought to see it from a calmer angle.",
            placeholder="e.g., I'm overwhelmed and falling behind...",
            height=80,
            key="sb_thought_in",
        )
        if st.button("Explore Perspective", key="sb_reframe_btn", width="stretch"):
            if thought.strip():
                with st.spinner("Looking for another angle…"):
                    try:
                        perspective = gemini_service.suggest_perspective(thought)
                        st.markdown(
                            f'<div class="dn-perspective"><b>Alternative Perspective</b><br>{safe_multiline(perspective)}</div>',
                            unsafe_allow_html=True,
                        )
                    except AIServiceError as e:
                        st.warning(str(e))
            else:
                st.info("Write a thought first.")

    with st.expander("🔒 Privacy & data"):
        st.caption(
            "Your writing, photos and voice notes are sent to Google's Gemini API to create replies and insights. "
            "Dainandini saves your conversation text and insights, but not the photos or voice notes themselves."
        )
        delete_all_clicked = st.button("Delete all my data", key="delete_all_btn", width="stretch")

    picture_src = safe_image_url(user["picture"])
    avatar = (
        f'<img src="{picture_src}" class="dn-avatar" alt="">'
        if picture_src
        else f'<div class="dn-avatar">{safe_text((user_name.strip() or "?")[0].upper())}</div>'
    )
    st.markdown(f"""
        <div class="dn-profile">
            {avatar}
            <div>
                <div class="dn-profile-name">{safe_text(user_name)}</div>
                <div class="dn-profile-email">{safe_text(user_email)}</div>
            </div>
        </div>
    """, unsafe_allow_html=True)
    if st.button("🚪 Sign Out", key="sidebar_logout_btn", width="stretch"):
        auth.logout_user()

if pending_delete:
    confirm_delete(pending_delete)
elif delete_all_clicked:
    confirm_delete_all()

# --- Top bar ---
col_bar, col_theme = st.columns([3.8, 1.2], vertical_alignment="center", gap="small")
with col_bar:
    pills = [f"🔥 <b>{curr_streak}d</b> streak", f"📝 <b>{total_entries}</b> reflections"]
    if entries:
        pills.insert(0, f"Latest mood: <b>{safe_text(entries[0].get('mood_category', '–'))}</b>")
    pills_html = "".join(f'<span class="dn-pill">{pill}</span>' for pill in pills)
    st.markdown(f"""
        <div class="dn-topbar">
            <div class="dn-brand">Dainandini</div>
            <div class="dn-pills">{pills_html}</div>
        </div>
    """, unsafe_allow_html=True)
with col_theme:
    if st.button("Theme", key="theme_btn", icon=":material/palette:", width="stretch"):
        theme_dialog()

tab_journal, tab_analytics = st.tabs(["✍️ Journal", "📊 Insights"])

# --- Journal tab ---
with tab_journal:
    st.markdown(f"""
        <div class="dn-greeting">Hi {safe_text(first_name)}, let's reflect</div>
        <div class="dn-muted">Write, add a voice note, or share a photo.</div>
    """, unsafe_allow_html=True)

    if not st.session_state.chat_history:
        st.session_state.chat_history = [{"role": "model", "content": "What is on your mind?"}]
    if st.session_state.chat_session is None:
        st.session_state.chat_session = gemini_service.create_chat_session(st.session_state.chat_history)

    chat_container = st.container(height=320, border=False, key="chat_scroll")
    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message("assistant" if msg["role"] == "model" else "user"):
                st.write(msg["content"])

    with st.container(key="composer"):
        col_attach, col_input = st.columns([1, 9], gap="small")
        with col_attach.popover("➕", help="Add photos or voice notes"):
            upload_key = st.session_state.uploader_key
            photos = st.file_uploader(
                "Photos", type=["jpg", "jpeg", "png", "heic", "heif", "webp", "gif", "bmp"],
                accept_multiple_files=True, key=f"photo_upl_{upload_key}",
            )
            voice_notes = st.file_uploader(
                "Voice notes", type=["wav", "mp3", "m4a", "mp4", "aac", "ogg", "flac", "webm"],
                accept_multiple_files=True, key=f"voice_upl_{upload_key}",
            )
            st.caption(f"Up to {MAX_FILES} photos and {MAX_FILES} voice notes, {MAX_TOTAL_MB}MB in total.")
            for voice_note in voice_notes:
                st.audio(voice_note)
            for photo in photos:
                try:
                    st.image(photo, width=160)
                except Exception:
                    st.caption(f"📎 {photo.name} (preview unavailable)")
        user_prompt = col_input.chat_input("Write your thoughts…")

    attached = [f"📷 {len(photos)} photo(s)"] * bool(photos) + [f"🎙️ {len(voice_notes)} voice note(s)"] * bool(voice_notes)
    if attached:
        st.caption("Attached: " + ", ".join(attached))
    attachments_error = attachment_problem(photos, voice_notes)
    if attachments_error:
        st.warning(attachments_error)

    # If the last reply failed, say so and offer a retry. The user's message is kept.
    retry_clicked = False
    if st.session_state.chat_error:
        st.warning(f"{st.session_state.chat_error} Your message is still here.")
        retry_clicked = st.button("↻ Try again", key="chat_retry_btn")

    new_prompt = user_prompt.strip() if user_prompt else ""
    if new_prompt or retry_clicked:
        if new_prompt:
            with chat_container:
                with st.chat_message("user"):
                    st.write(new_prompt)
            st.session_state.chat_history.append({"role": "user", "content": new_prompt})

        # Send every message that has no reply yet, so nothing is lost after a failure
        unanswered = []
        for m in reversed(st.session_state.chat_history):
            if m["role"] != "user":
                break
            unanswered.insert(0, m["content"])

        with chat_container:
            with st.chat_message("assistant"):
                placeholder = st.empty()
                placeholder.markdown("*Thinking…*")
                try:
                    if attachments_error:
                        raise AIServiceError(attachments_error)
                    reply = gemini_service.send_chat_message(
                        st.session_state.chat_session,
                        "\n\n".join(unanswered),
                        image_files=[(f.getvalue(), f.type) for f in photos] if photos else None,
                        audio_files=[(f.getvalue(), f.type) for f in voice_notes] if voice_notes else None,
                    )
                    st.session_state.chat_history.append({"role": "model", "content": reply})
                    st.session_state.chat_error = None
                    st.session_state.sent_audio |= bool(voice_notes)
                    st.session_state.sent_image |= bool(photos)
                    st.session_state.uploader_key += 1  # clears the sent attachments
                except AIServiceError as e:
                    st.session_state.chat_error = str(e)
                except Exception:
                    logger.exception("Unexpected chat error")
                    st.session_state.chat_error = gemini_service.USER_FACING_ERROR_MESSAGE
        st.rerun()

    with st.form("save_reflection_form"):
        # A reopened reflection keeps its own title; a new one gets a suggestion
        active_entry = st.session_state.active_entry or {}
        now_local = datetime.now(user_tz)
        time_of_day = "Morning" if now_local.hour < 12 else ("Afternoon" if now_local.hour < 17 else "Evening")
        default_title = active_entry.get("title") or f"{time_of_day} Reflection • {now_local.strftime('%b %d')}"

        col_title, col_place, col_save = st.columns([1.8, 1.2, 1.4], gap="small")
        entry_title = col_title.text_input(
            "Title", value=default_title, key=f"title_{st.session_state.conversation}",
            label_visibility="collapsed", placeholder="Title",
        )
        place = col_place.selectbox(
            "Place", ["Campus", "Workplace", "Home", "Travel", "Nature", "Social"],
            index=None, accept_new_options=True, key=f"place_{st.session_state.conversation}",
            label_visibility="collapsed", placeholder="Place (optional)",
        )
        save_action = col_save.form_submit_button("🔮 Analyze & Save", width="stretch")

        if save_action:
            has_audio = bool(voice_notes or st.session_state.sent_audio or active_entry.get("has_audio"))
            has_image = bool(photos or st.session_state.sent_image or active_entry.get("has_image"))
            has_text = any(m["role"] == "user" for m in st.session_state.chat_history)

            if not (has_text or has_audio or has_image):
                st.info("Share a thought, voice note, or photo before saving.")
            elif attachments_error:
                st.info("Your reflection isn't saved yet. Remove some attachments and try again.")
            else:
                with st.spinner("Analyzing and saving your reflection…"):
                    try:
                        transcript = st.session_state.chat_history.copy()
                        analysis = gemini_service.analyze_reflection(
                            chat_history=transcript,
                            audio_files=[(f.getvalue(), f.type) for f in voice_notes],
                            image_files=[(f.getvalue(), f.type) for f in photos],
                            context_hint=place or active_entry.get("location_tag"),
                        )

                        doc = {
                            "title": entry_title.strip() or default_title,
                            "content": "\n".join(
                                f"{'User' if m['role'] == 'user' else 'AI'}: {m['content']}" for m in transcript
                            ),
                            "chat_transcript": transcript,
                            "summary": analysis.summary,
                            "mood_category": analysis.mood_category,
                            "mood_score": analysis.mood_score,
                            "theme_tags": analysis.theme_tags,
                            "reflection_prompt": analysis.reflection_prompt,
                            "location_tag": analysis.location_tag,
                            "perspective_note": analysis.perspective_note,
                            "has_audio": has_audio,
                            "has_image": has_image,
                        }
                        
                        # Update a reopened reflection. If it was deleted meanwhile, store it again
                        # with its original date.
                        updated = bool(active_entry) and firestore_service.update_journal_entry(
                            user_id, active_entry["id"], doc
                        )
                        if not updated:
                            doc["created_at"] = active_entry.get("created_at") or datetime.now(timezone.utc)
                            firestore_service.create_journal_entry(user_id, doc)

                        reset_conversation()
                        st.toast("Reflection saved.", icon="🔮")
                        st.rerun()
                    except AIServiceError as e:
                        st.warning(f"{e} Your reflection isn't saved yet, but your conversation is still here.")
                    except Exception:
                        logger.exception("Save reflection error")
                        st.warning("We couldn't save your reflection right now. Your conversation is still here; please try again in a moment.")

# --- Insights tab ---
with tab_analytics:
    avg_mood = sum(e.get("mood_score", 5) for e in entries) / total_entries if total_entries else 0
    st.markdown(f"""
        <div class="dn-metrics">
            <div class="dn-metric"><span>Current streak (days)</span><strong>{curr_streak}</strong></div>
            <div class="dn-metric"><span>Best streak (days)</span><strong>{max_streak}</strong></div>
            <div class="dn-metric"><span>Reflections</span><strong>{total_entries}</strong></div>
            <div class="dn-metric"><span>Average mood (of 10)</span><strong>{avg_mood:.1f}</strong></div>
        </div>
    """, unsafe_allow_html=True)

    chart_config = {"displayModeBar": False}
    col_mood, col_topics = st.columns(2, gap="large")
    try:
        col_mood.plotly_chart(analytics.generate_mood_trend_chart(entries, user_tz, current_theme()), width="stretch", theme=None, config=chart_config)
        col_topics.plotly_chart(analytics.generate_theme_distribution_chart(entries, current_theme()), width="stretch", theme=None, config=chart_config)
    except Exception:
        logger.exception("Chart error")
        st.warning("The charts couldn't load. Please refresh in a moment.")

    st.markdown("### 🌌 Weekly Digest")
    st.markdown('<div class="dn-muted">A short summary of your moods and themes from the past 7 days.</div>', unsafe_allow_html=True)
    if st.button("✨ Generate Weekly Digest", width="stretch"):
        week_ago = datetime.now(user_tz) - timedelta(days=7)
        localized = [{**e, "created_at": to_local(e.get("created_at"), user_tz)} for e in entries]
        week_entries = [e for e in localized if e["created_at"] and e["created_at"] >= week_ago]
        if not week_entries:
            st.info("You have no reflections from the past 7 days.")
        else:
            with st.spinner("Writing your digest…"):
                try:
                    digest = gemini_service.generate_weekly_digest(week_entries)
                    # Plain Markdown: Streamlit escapes any HTML in the AI text
                    with st.container(key="digest_paper"):
                        st.markdown(digest)
                except AIServiceError as e:
                    st.warning(str(e))

st.markdown("""
    <div class="dn-footer dn-muted">
        Dainandini is an AI journaling companion for personal insight, not medical or mental health advice.
    </div>
""", unsafe_allow_html=True)
