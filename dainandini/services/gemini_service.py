"""Gemini: chat, reflection analysis, Perspective Shift and the weekly digest."""
import logging
from io import BytesIO
from typing import Any, Dict, List, Optional

import httpx
import pillow_heif
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel, Field, ValidationError

from dainandini.core.brand import MOODS
from dainandini.core.config import GEMINI_API_KEY
from dainandini.core.entries import entry_mood
from dainandini.services.prompts import (
    CHAT_INSTRUCTION, DIGEST_INSTRUCTION, PERSPECTIVE_INSTRUCTION, analysis_prompt, digest_prompt, perspective_prompt,
)

logger = logging.getLogger(__name__)
pillow_heif.register_heif_opener()

PRIMARY_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODEL = "gemini-3.6-flash"  # used when the primary model is slow, busy or retired

# Each model gets one attempt, so a reply takes at most twice this long
TEXT_TIMEOUT_SECONDS = 15
FILES_TIMEOUT_SECONDS = 60
USER_FACING_BUSY_MESSAGE = (
    "The AI companion is busy right now. Please try again in a few seconds."
)
USER_FACING_ERROR_MESSAGE = (
    "The AI companion couldn't respond just now. Please try again in a moment."
)


class AIServiceError(Exception):
    """Gemini failed. `str(error)` is always safe to show; details go to the log."""


def _friendly_error(exc: Optional[Exception] = None) -> AIServiceError:
    busy = exc is not None and is_transient_error(exc)
    return AIServiceError(USER_FACING_BUSY_MESSAGE if busy else USER_FACING_ERROR_MESSAGE)


def _log_failure(action: str, exc: Exception) -> None:
    """Log a failure without writing journal text to the logs.

    Pydantic errors quote the AI's output, which describes the user's entry.
    """
    if isinstance(exc, ValidationError):
        detail = exc.errors(include_input=False, include_url=False, include_context=False)
    else:
        detail = str(exc)
    logger.error("%s failed (%s): %s", action, type(exc).__name__, detail)


# Image formats sent to Gemini as they are; anything else is converted to JPEG
GEMINI_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def prepare_image_for_gemini(image_data: bytes, mime_type: str) -> tuple[bytes, str]:
    """Convert formats such as HEIC, GIF and BMP to JPEG, which Gemini accepts."""
    if mime_type.lower() in GEMINI_IMAGE_TYPES:
        return image_data, mime_type

    with Image.open(BytesIO(image_data)) as image:
        jpeg_buffer = BytesIO()
        image.convert("RGB").save(jpeg_buffer, format="JPEG")
        return jpeg_buffer.getvalue(), "image/jpeg"


def is_readable_image(image_data: bytes) -> bool:
    """False for damaged or mislabelled photos, which would make every reply fail."""
    try:
        with Image.open(BytesIO(image_data)) as image:
            image.verify()
        return True
    except Exception:
        return False


# --- What Gemini returns for a saved reflection ---

# Gemini reads these descriptions (and would read a docstring here), so they are part of the prompt
class ReflectionResponse(BaseModel):
    summary: str = Field(
        description="A concise, empathetic summary of the journal entry and conversation (1-2 sentences)."
    )
    mood_category: str = Field(
        description="The primary mood category. Must be one of: Joy, Sadness, Anger, Anxiety, Calm, Gratitude, Frustration, Hope."
    )
    mood_score: int = Field(
        description="An integer mood score from 1 (deep distress / very low energy) to 10 (exceptionally positive / high energy)."
    )
    theme_tags: List[str] = Field(
        description="A list of 2 to 4 relevant theme tags (e.g., 'Work', 'Relationships', 'Gratitude', 'Stress', 'Health')."
    )
    reflection_prompt: str = Field(
        description="A personalized, warm, and thought-provoking question to prompt deeper self-reflection in the next journaling session."
    )
    location_tag: str = Field(
        default="Home",
        description="Primary detected or inferred context: e.g., 'Campus', 'Workplace', 'Home', 'Travel', 'Nature', 'Social'."
    )
    perspective_note: Optional[str] = Field(
        default=None,
        description="A gentle, empathetic personal insight or constructive perspective shift if self-doubt or heavy feelings are expressed. None if the entry is already positive, resilient, or neutral."
    )


CHAT_CONFIG = types.GenerateContentConfig(
    system_instruction=CHAT_INSTRUCTION,
    temperature=0.7,
    top_p=0.9,
)


def get_gemini_client() -> Optional[genai.Client]:
    """The Gemini client, or None without a key. In demo mode there never is one."""
    if not GEMINI_API_KEY:
        logger.info("No Gemini key (always so in demo mode). Gemini is off.")
        return None
    try:
        return genai.Client(api_key=GEMINI_API_KEY)
    except Exception as e:
        logger.error(f"Failed to initialize Gemini client: {e}")
        return None


client = get_gemini_client()


# --- Time Limits and Fallback ---

def is_transient_error(exc: Exception) -> bool:
    """True when Gemini is slow, busy or unreachable right now, so trying again may work."""
    return isinstance(exc, httpx.TransportError) or getattr(exc, "code", None) in (408, 429, 500, 502, 503, 504)


def _should_try_fallback(exc: Exception) -> bool:
    """True when another model may work: this one has a passing problem, or no longer exists."""
    return is_transient_error(exc) or getattr(exc, "code", None) == 404


def _one_attempt(config: types.GenerateContentConfig, has_files: bool) -> types.GenerateContentConfig:
    """The same config with a time limit and no automatic retries."""
    seconds = FILES_TIMEOUT_SECONDS if has_files else TEXT_TIMEOUT_SECONDS
    return config.model_copy(update={"http_options": types.HttpOptions(
        timeout=seconds * 1000, retry_options=types.HttpRetryOptions(attempts=1),
    )})


def generate_content(contents: Any, config: types.GenerateContentConfig, has_files: bool = False) -> Any:
    """Generate content with the primary model, then with the fallback model if needed."""
    config = _one_attempt(config, has_files)
    try:
        return client.models.generate_content(model=PRIMARY_MODEL, contents=contents, config=config)
    except Exception as e:
        if not _should_try_fallback(e):
            raise
        logger.warning(f"{PRIMARY_MODEL} failed ({type(e).__name__}); using {FALLBACK_MODEL}.")
        return client.models.generate_content(model=FALLBACK_MODEL, contents=contents, config=config)


def _require_text(response: Any) -> str:
    """Return the reply text, or raise if Gemini returned nothing usable."""
    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise ValueError("Gemini returned an empty response.")
    return text


def _attachment_parts(image_files: Optional[list], audio_files: Optional[list]) -> List[types.Part]:
    """Turn (bytes, MIME type) pairs into Gemini message parts."""
    files = [prepare_image_for_gemini(data, mime) for data, mime in image_files or []]
    files += audio_files or []
    return [types.Part.from_bytes(data=data, mime_type=mime) for data, mime in files]


def send_chat_message(
    chat_session: Any,
    message: str,
    image_files: list = None,
    audio_files: list = None,
) -> str:
    """
    Sends a message to an active chat session, using the fallback model if needed.
    Raises AIServiceError, whose text is safe to show, when no reply is available.
    """
    if not chat_session:
        logger.error("Chat message not sent: no active Gemini chat session.")
        raise _friendly_error()

    try:
        attachments = _attachment_parts(image_files, audio_files)
        message_content = [message, *attachments] if attachments else message
    except Exception as e:
        _log_failure("Preparing chat attachments", e)
        raise AIServiceError("One of your attachments couldn't be read.") from e

    config = _one_attempt(CHAT_CONFIG, has_files=bool(attachments))
    try:
        try:
            response = chat_session.send_message(message_content, config=config)
        except Exception as e:
            if not _should_try_fallback(e):
                raise
            logger.warning(f"{PRIMARY_MODEL} failed ({type(e).__name__}); using {FALLBACK_MODEL} for this reply.")
            response = _reply_with_fallback(chat_session, message_content, config)
        return _require_text(response)
    except Exception as e:
        _log_failure("Chat reply", e)
        raise _friendly_error(e) from e


def _reply_with_fallback(chat_session: Any, message_content: Any, config: types.GenerateContentConfig) -> Any:
    """Answer with the fallback model and add the exchange to the original chat."""
    history = chat_session.get_history(curated=True)
    fallback_chat = client.chats.create(model=FALLBACK_MODEL, config=config, history=history)
    response = fallback_chat.send_message(message_content)
    user_turn, *reply = fallback_chat.get_history()[len(history):]
    chat_session.record_history(user_turn, reply, is_valid=bool(getattr(response, "text", None)))
    return response


# --- Chat Sessions ---

def build_chat_history(messages: List[Dict[str, str]]) -> List[types.Content]:
    """
    Turn saved messages into Gemini history. It starts at the first user message,
    because Gemini rejects a history that opens with a model turn, and stops at the
    last reply, because unanswered messages are sent again with the next one.
    """
    turns = [m for m in messages if (m.get("content") or "").strip()]
    while turns and turns[0]["role"] != "user":
        turns.pop(0)
    while turns and turns[-1]["role"] == "user":
        turns.pop()
    return [
        types.Content(
            role="user" if m["role"] == "user" else "model",
            parts=[types.Part(text=m["content"])],
        )
        for m in turns
    ]


def create_chat_session(
    messages: Optional[List[Dict[str, str]]] = None,
) -> Optional[Any]:
    """
    Start a multi-turn chat with the system instruction. Pass `messages` to
    continue a saved reflection. Returns None if Gemini isn't configured.
    """
    if not client:
        return None
    try:
        return client.chats.create(
            model=PRIMARY_MODEL,
            config=CHAT_CONFIG,
            history=build_chat_history(messages or []),
        )
    except Exception as e:
        _log_failure("Creating the chat session", e)
        return None


# --- Reflection Analysis ---

def analyze_reflection(
    chat_history: List[Dict[str, str]],
    context_hint: Optional[str] = None,
    audio_files: Optional[List[Any]] = None,
    image_files: Optional[List[Any]] = None,
) -> ReflectionResponse:
    """
    Turn a conversation and its attachments into a mood, themes and insights.
    Raises AIServiceError on failure; it never invents a mood or score.
    """
    if not client:
        logger.error("Reflection analysis skipped: Gemini client is not initialized.")
        raise _friendly_error()

    try:
        transcript = "\n".join(
            f"{'User' if msg['role'] == 'user' else 'Dainandini'}: {msg['content']}" for msg in chat_history
        )
        contents = _attachment_parts(image_files, audio_files)

        contents.append(analysis_prompt(transcript, context_hint))

        response = generate_content(
            contents=contents,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ReflectionResponse,
                temperature=0.2,  # steadier moods and themes than in chat
            ),
            has_files=len(contents) > 1,  # the prompt itself is one part
        )

        return ReflectionResponse.model_validate_json(response.text)
    except Exception as e:
        _log_failure("Reflection analysis", e)
        raise _friendly_error(e) from e


def suggest_perspective(thought_text: str) -> str:
    """Offer a gentle alternative view of a difficult thought."""
    if not client:
        logger.error("Perspective Shift skipped: Gemini client is not initialized.")
        raise _friendly_error()

    try:
        response = generate_content(
            contents=perspective_prompt(thought_text.strip()),
            config=types.GenerateContentConfig(
                temperature=0.7,
                system_instruction=PERSPECTIVE_INSTRUCTION,
            ),
        )
        return _require_text(response)
    except Exception as e:
        _log_failure("Perspective Shift", e)
        raise _friendly_error(e) from e


# --- Weekly Digest ---

def _describe_mood(entry: Dict[str, Any]) -> str:
    """The mood for the digest. The user's own choice counts more than the AI's estimate."""
    mood = entry_mood(entry)
    if not mood:
        return "not known"
    source = "chosen by the user" if entry.get("mood") else "estimated by AI"
    return f"{MOODS[mood]}, {mood} of 5 ({source})"


def generate_weekly_digest(entries: List[Dict[str, Any]]) -> str:
    """Write a Markdown summary of the given entries' moods, themes and progress."""
    if not client:
        logger.error("Weekly digest skipped: Gemini client is not initialized.")
        raise _friendly_error()

    try:
        entries_summary = []
        for i, entry in enumerate(entries):
            date_str = str(entry.get("created_at"))[:10]
            entries_summary.append(
                f"Entry #{i+1} ({date_str}):\n"
                f"- Summary: {entry.get('summary', 'N/A')}\n"
                f"- Mood: {_describe_mood(entry)}\n"
                f"- Theme Tags: {', '.join(entry.get('theme_tags') or []) or 'N/A'}\n"
                f"- Content excerpt: {str(entry.get('content', ''))[:300]}..."
            )

        entries_text = "\n\n".join(entries_summary)

        response = generate_content(
            contents=digest_prompt(entries_text),
            config=types.GenerateContentConfig(
                temperature=0.6,
                system_instruction=DIGEST_INSTRUCTION,
            ),
        )
        return _require_text(response)
    except Exception as e:
        _log_failure("Weekly digest", e)
        raise _friendly_error(e) from e
