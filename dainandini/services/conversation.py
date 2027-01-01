"""The open conversation: messages, attachments, replies and saving."""
import logging
import re
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

import streamlit as st

from dainandini.services import firestore_service, gemini_service
from dainandini.services.gemini_service import AIServiceError

logger = logging.getLogger(__name__)

PHOTO_TYPES = ["jpg", "jpeg", "png", "heic", "heif", "webp", "gif", "bmp"]
AUDIO_TYPES = ["wav", "mp3", "m4a", "mp4", "aac", "ogg", "flac", "webm"]
MAX_FILES = 10  # photos, and the same number of voice notes
MAX_TOTAL_MB = 60  # all attachments of one message; Gemini accepts about 100MB per request


def start(entry: Optional[Dict[str, Any]] = None, day: Optional[date] = None):
    """Open a saved entry, or a new reflection for `day` (today if not given)."""
    state = st.session_state
    state.chat_history = load_transcript(entry) if entry else []
    state.active_entry = entry
    state.new_entry_day = day
    state.chat_session = None  # created again from the history when it is needed
    state.awaiting_reply = False
    state.chat_error = None
    state.dirty = False
    state.page = "journal"


def load_transcript(entry: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Messages of a saved entry. Older entries only have plain text."""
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


def is_audio(file) -> bool:
    return file.name.rsplit(".", 1)[-1].lower() in AUDIO_TYPES


def attachment_problem(files: list) -> str:
    """Why these attachments can't be sent, or "" if they can."""
    voice_notes = sum(is_audio(f) for f in files)
    if voice_notes > MAX_FILES or len(files) - voice_notes > MAX_FILES:
        return f"Please attach at most {MAX_FILES} photos and {MAX_FILES} voice notes."
    if sum(f.size for f in files) > MAX_TOTAL_MB * 1024 * 1024:
        return f"Your attachments are larger than {MAX_TOTAL_MB}MB in total. Please attach fewer or smaller files."
    for file in files:
        if not is_audio(file) and not gemini_service.is_readable_image(file.getvalue()):
            return f"“{file.name}” couldn't be read as a photo. Please attach another one."
    return ""


def _describe(files: list) -> str:
    """Text for a message that only has attachments, so it isn't saved empty."""
    voice_notes = sum(is_audio(f) for f in files)
    photos = len(files) - voice_notes
    parts = []
    if photos:
        parts.append(f"{photos} photo{'s' * (photos > 1)}")
    if voice_notes:
        parts.append(f"{voice_notes} voice note{'s' * (voice_notes > 1)}")
    return f"Shared {' and '.join(parts)}."


def add_message(text: str, files: list = ()):
    """Add the user's message. The reply is written on the next run."""
    state = st.session_state
    files = list(files)
    problem = attachment_problem(files)
    if problem:
        state.attachment_error = problem
        state.draft = text  # put the words back in the composer
        return
    text = text.strip()
    if not text and not files:
        return
    message = {"role": "user", "content": text or _describe(files)}
    if files:
        message["files"] = [(f.getvalue(), f.type, is_audio(f)) for f in files]
    state.chat_history.append(message)
    state.dirty = True
    state.awaiting_reply = True
    state.chat_error = None


def _unanswered() -> List[Dict[str, Any]]:
    """Messages after the last reply. All of them are sent, so none is lost after a failure."""
    messages = []
    for message in reversed(st.session_state.chat_history):
        if message["role"] != "user":
            break
        messages.insert(0, message)
    return messages


def has_unanswered_files() -> bool:
    return any(m.get("files") for m in _unanswered())


def drop_unanswered_files():
    """Keep the words of the unanswered messages but not their attachments."""
    for message in _unanswered():
        message.pop("files", None)


def _files(messages: List[Dict[str, Any]], audio: bool) -> list:
    return [(data, mime) for m in messages for data, mime, is_voice in m.get("files", []) if is_voice == audio]


def write_reply():
    """Ask Gemini to answer. On failure the user's message stays and `chat_error` says what to do."""
    state = st.session_state
    pending = _unanswered()
    try:
        if state.chat_session is None:
            state.chat_session = gemini_service.create_chat_session(_plain(state.chat_history))
        reply = gemini_service.send_chat_message(
            state.chat_session,
            "\n\n".join(m["content"] for m in pending),
            image_files=_files(pending, audio=False),
            audio_files=_files(pending, audio=True),
        )
        state.chat_history.append({"role": "model", "content": reply})
        state.chat_error = None
    except AIServiceError as e:
        state.chat_error = str(e)
    except Exception:
        logger.exception("Unexpected chat error")
        state.chat_error = gemini_service.USER_FACING_ERROR_MESSAGE
    state.awaiting_reply = False


def _plain(history: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Messages without their attachments, as they are stored."""
    return [{"role": m["role"], "content": m["content"]} for m in history]


def _session_files(audio: bool, budget: int) -> list:
    """Attachments sent in this session, up to `budget` bytes."""
    chosen = []
    for data, mime in _files(st.session_state.chat_history, audio):
        if len(data) > budget:
            break
        budget -= len(data)
        chosen.append((data, mime))
    return chosen


def save(user_id: str, title: str, place: str, day: date, mood: Optional[int]) -> bool:
    """Save the conversation, updating a reopened entry in place.

    Returns False if it was saved without AI insights because Gemini was
    unavailable. Storage problems raise.
    """
    state = st.session_state
    active = state.active_entry or {}
    transcript = _plain(state.chat_history)
    photos, voice_notes = _files(state.chat_history, False), _files(state.chat_history, True)
    doc = {
        "title": title,
        "place": place,
        "entry_date": day.isoformat(),
        "mood": mood,
        "content": "\n".join(f"{'User' if m['role'] == 'user' else 'AI'}: {m['content']}" for m in transcript),
        "chat_transcript": transcript,
        "has_audio": bool(voice_notes or active.get("has_audio")),
        "has_image": bool(photos or active.get("has_image")),
    }

    half = MAX_TOTAL_MB * 1024 * 1024 // 2
    try:
        analysis = gemini_service.analyze_reflection(
            chat_history=transcript,
            image_files=_session_files(False, half),
            audio_files=_session_files(True, half),
            context_hint=place or active.get("location_tag"),
        )
        doc.update(analysis.model_dump())
    except AIServiceError:
        # Save without AI fields. Nothing is invented, and an older analysis is kept.
        analysis = None

    entry_id = active.get("id")
    if not (entry_id and firestore_service.update_journal_entry(user_id, entry_id, doc)):
        # New, or deleted meanwhile: store it, keeping the original date if there is one
        doc["created_at"] = active.get("created_at") or datetime.now(timezone.utc)
        entry_id = firestore_service.create_journal_entry(user_id, doc)

    state.active_entry = {**active, **doc, "id": entry_id}
    state.dirty = False
    return analysis is not None
