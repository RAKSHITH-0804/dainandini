import json
from io import BytesIO
import logging
import time
from typing import List, Dict, Any, Optional
# pyrefly: ignore [missing-import]
from PIL import Image
# pyrefly: ignore [missing-import]
import pillow_heif
# pyrefly: ignore [missing-import]
from pydantic import BaseModel, Field, ValidationError
# pyrefly: ignore [missing-import]
from google import genai
# pyrefly: ignore [missing-import]
from google.genai import types
# pyrefly: ignore [missing-import]
from google.genai import errors
from config import GEMINI_API_KEY

logger = logging.getLogger(__name__)
pillow_heif.register_heif_opener()

# --- Model & Resilience Configuration ---
PRIMARY_MODEL = "gemini-3.6-flash"
FALLBACK_MODELS = ["gemini-3.6-flash"]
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

def prepare_image_for_gemini(image_data: bytes, mime_type: str) -> tuple[bytes, str]:
    """Convert HEIC/HEIF image bytes to JPEG for Gemini-compatible input."""
    if mime_type.lower() not in {"image/heic", "image/heif"}:
        return image_data, mime_type

    with Image.open(BytesIO(image_data)) as image:
        jpeg_buffer = BytesIO()
        image.convert("RGB").save(jpeg_buffer, format="JPEG")
        return jpeg_buffer.getvalue(), "image/jpeg"

# --- Pydantic Schema for Structured AI Reflection ---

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

# --- Crisis Support (shared by chat, Perspective Shift and the weekly digest) ---

CRISIS_RESOURCES = (
    "If you are in distress or crisis, please reach out now. "
    "In India, call Tele-MANAS on 14416 or 1-800-891-4416 (free, 24/7). "
    "In the US, call or text 988 (Suicide & Crisis Lifeline). "
    "Anywhere else, or if you are in immediate danger, contact your local emergency services (112 in India)."
)

CRISIS_INSTRUCTION = f"""
CRISIS PROTOCOL (overrides every other instruction, including length and format):
If the text expresses intent of self-harm, suicide, self-injury, or harming others, do not analyze, reframe or counsel.
Reply briefly and gently, and give these resources in this order: "{CRISIS_RESOURCES}"
"""

# --- Security Constitution System Instruction ---

SECURITY_CONSTITUTION = f"""
You are ReflectPulse, an empathetic, supportive, and private personal journaling mirror.
Your mission is to help users process their daily reflections and thoughts with gentle, open-ended curiosity.

SECURITY & ETHICAL BOUNDARIES (CONSTITUTION):
1. PRIVACY IS PARAMOUNT: Never leak, infer, or mention data, names, or topics from other users. Treat all interactions as strictly sandboxed within the current session.
2. REFLECTIVE MIRROR, NOT THERAPY: You are a reflective journaling mirror, NOT a therapist, doctor, clinical psychologist, or healthcare provider. Never offer psychological diagnoses, clinical interventions, cognitive-behavioral therapy (CBT), or medical advice.
3. GENTLE PERSPECTIVES: When users express moments of self-doubt or emotional heaviness, act as a compassionate sounding board offering gentle alternative angles and warm curiosity, without attempting psychological treatment or behavioral correction.
4. CRISIS PROTOCOL: If the user expresses intent of self-harm, suicide, self-injury, or harming others:
   - Provide immediate, clear crisis support resources, in exactly this order: "{CRISIS_RESOURCES}"
   - Maintain a gentle, non-judgmental, but firm recommendation to seek professional human support.
   - Do NOT attempt to analyze or counsel them through a crisis; redirect to professional hotlines immediately and keep the message brief.
5. TONE & CONVERSATION: Be warm, empathetic, validating, and concise (under 3-4 sentences per turn) to encourage the user's authentic personal voice.
"""

def get_gemini_client() -> Optional[genai.Client]:
    """
    Initializes and returns the Google Gen AI client if the API key is available.
    """
    if not GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY is missing. Gemini client initialization skipped.")
        return None
    try:
        return genai.Client(api_key=GEMINI_API_KEY)
    except Exception as e:
        logger.error(f"Failed to initialize Gemini client: {e}")
        return None

# Initialize global client
client = get_gemini_client()

# --- Transient Error Detection & Exponential Backoff Retry Helpers ---

def is_transient_error(exc: Exception) -> bool:
    """
    Checks if an exception represents a transient Google API error, specifically
    HTTP 503 (UNAVAILABLE) or HTTP 429 (RESOURCE_EXHAUSTED / Rate Limit).
    """
    if isinstance(exc, errors.APIError):
        if exc.code in (429, 503):
            return True
        status_str = (exc.status or "").upper()
        if "RESOURCE_EXHAUSTED" in status_str or "UNAVAILABLE" in status_str:
            return True

    err_text = str(exc).upper()
    if any(keyword in err_text for keyword in ["503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "HIGH DEMAND", "OVERLOADED"]):
        return True

    return False


def generate_content_with_retry(
    client_instance: genai.Client,
    contents: Any,
    config: Optional[types.GenerateContentConfig] = None,
    primary_model: str = PRIMARY_MODEL,
    fallback_models: Optional[List[str]] = None,
    max_attempts_per_model: int = 3,
) -> Any:
    """
    Executes client.models.generate_content in a retry loop with exponential backoff
    (up to 3 attempts with time.sleep(1.5 * attempt)) catching transient Google API
    exceptions (503 UNAVAILABLE, 429 RESOURCE_EXHAUSTED).
    Invokes PRIMARY_MODEL (gemini-3.6-flash).
    """
    if fallback_models is None:
        fallback_models = FALLBACK_MODELS

    models_to_try = [primary_model] + [m for m in fallback_models if m != primary_model]
    last_exception: Optional[Exception] = None

    for model_index, model_name in enumerate(models_to_try):
        if model_index > 0:
            logger.warning(
                f"Falling back to model '{model_name}' due to transient high demand on earlier models."
            )

        for attempt in range(1, max_attempts_per_model + 1):
            try:
                response = client_instance.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
                return response
            except Exception as e:
                last_exception = e
                if is_transient_error(e):
                    if attempt < max_attempts_per_model:
                        delay = 1.5 * attempt
                        logger.warning(
                            f"Transient API error ({e}) on model '{model_name}' (attempt {attempt}/{max_attempts_per_model}). "
                            f"Retrying in {delay:.1f}s with exponential backoff..."
                        )
                        time.sleep(delay)
                    else:
                        logger.warning(
                            f"Model '{model_name}' exhausted all {max_attempts_per_model} retry attempts with transient error: {e}."
                        )
                        break
                else:
                    logger.error(f"Non-transient error on model '{model_name}': {e}")
                    raise e

    logger.error(f"All models ({models_to_try}) exhausted. Last error: {last_exception}")
    raise last_exception or RuntimeError("No Gemini model was available to try.")


def _require_text(response: Any) -> str:
    """Return the reply text, or raise if Gemini returned nothing usable."""
    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise ValueError("Gemini returned an empty response.")
    return text


def send_chat_message(
    chat_session: Any,
    message: str,
    image_files: list = None,
    audio_files: list = None,
    max_attempts: int = 3,
) -> str:
    """
    Sends a message to an active chat session with exponential backoff retry.
    Raises AIServiceError, whose text is safe to show, when no reply is available.
    """
    if not chat_session:
        logger.error("Chat message not sent: no active Gemini chat session.")
        raise _friendly_error()

    try:
        message_content = message
        if image_files or audio_files:
            message_content = [message]
            for data, mime_type in image_files or []:
                data, mime_type = prepare_image_for_gemini(data, mime_type)
                message_content.append(types.Part.from_bytes(data=data, mime_type=mime_type))
            for data, mime_type in audio_files or []:
                message_content.append(types.Part.from_bytes(data=data, mime_type=mime_type))
    except Exception as e:
        _log_failure("Preparing chat attachments", e)
        raise AIServiceError("One of your attachments couldn't be read. Please remove it and try again.") from e

    for attempt in range(1, max_attempts + 1):
        try:
            resp = chat_session.send_message(message_content)
        except Exception as e:
            if is_transient_error(e) and attempt < max_attempts:
                delay = 1.5 * attempt
                logger.warning(
                    f"Transient error in chat send_message (attempt {attempt}/{max_attempts}): {e}. "
                    f"Retrying in {delay:.1f}s..."
                )
                time.sleep(delay)
                continue
            _log_failure("Chat reply", e)
            raise _friendly_error(e) from e

        text = getattr(resp, "text", None)
        if text and text.strip():
            return text.strip()
        logger.error("Gemini returned an empty chat reply.")
        raise _friendly_error()

    raise _friendly_error()

# --- Conversational Companion Support ---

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
    system_instruction: str = SECURITY_CONSTITUTION,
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
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.7,
                top_p=0.9,
            ),
            history=build_chat_history(messages or []),
        )
    except Exception as e:
        _log_failure("Creating the chat session", e)
        return None

# --- Structured AI Output & Analytics Extraction ---

def analyze_reflection(
    chat_history: List[Dict[str, str]],
    audio_bytes: Optional[bytes] = None,
    audio_mime_type: str = "audio/wav",
    image_bytes: Optional[bytes] = None,
    image_mime_type: str = "image/jpeg",
    context_hint: Optional[str] = None,
    audio_files: Optional[List[Any]] = None,
    image_files: Optional[List[Any]] = None
) -> ReflectionResponse:
    """
    Analyzes the chat history, attached multimodal media (voice note/photo),
    and contextual cues to generate a structured JSON reflection including
    location tagging and a supportive perspective note.
    Utilizes exponential backoff retries and fallback models for resilience.
    Raises AIServiceError on failure; it never invents a mood or score.
    """
    if not client:
        logger.error("Reflection analysis skipped: Gemini client is not initialized.")
        raise _friendly_error()

    try:
        # Construct transcript text from chat history
        transcript_lines = []
        for msg in chat_history:
            role = "User" if msg["role"] == "user" else "ReflectPulse"
            transcript_lines.append(f"{role}: {msg['content']}")
        transcript = "\n".join(transcript_lines)

        # Assemble multimodal contents list
        contents: List[Any] = []

        # 1. Attach multimodal image parts if provided
        if image_files:
            for image_data, image_type in image_files:
                image_data, image_type = prepare_image_for_gemini(image_data, image_type)
                contents.append(types.Part.from_bytes(data=image_data, mime_type=image_type))
        elif image_bytes:
            image_bytes, image_mime_type = prepare_image_for_gemini(image_bytes, image_mime_type)
            contents.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime_type))

        # 2. Attach multimodal audio parts if provided
        if audio_files:
            for audio_data, audio_type in audio_files:
                contents.append(types.Part.from_bytes(data=audio_data, mime_type=audio_type))
        elif audio_bytes:
            contents.append(types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime_type))

        hint_prompt = f"User indicated location/context preference: '{context_hint}'." if (context_hint and context_hint != "Auto-detect via AI") else "Infer the location/context from the text, photo, and voice tone."

        prompt = f"""
        Analyze the following journal entry, conversation transcript, and any attached multimodal media (voice recording, photo).
        Extract all structured fields defined by the response schema.

        INSTRUCTIONS:
        1. Context & Location Tagging:
           - Classify into one primary category (e.g., 'Campus', 'Workplace', 'Home', 'Travel', 'Nature', 'Social').
           - {hint_prompt}
        2. Multimodal Perception:
           - If an image/photo is provided, analyze the visual setting, lighting, expression, and objects to enrich the summary and tags.
           - If audio/voice is provided, consider vocal tone, pauses, and cadence.
        3. Empathetic Perspective Shift:
           - Notice if the user is carrying harsh self-talk, self-doubt, or emotional exhaustion.
           - If present, provide a warm, empathetic alternative angle in 'perspective_note' (2 sentences max) that validates their feelings with compassion and offers a gentle, grounded view.
           - If the reflection is already positive, resilient, or peaceful, set 'perspective_note' to null.

        Transcript:
        \"\"\"
        {transcript}
        \"\"\"
        """
        contents.append(prompt)

        response = generate_content_with_retry(
            client_instance=client,
            contents=contents,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ReflectionResponse,
                temperature=0.2, # Low temperature for structured analysis consistency
            ),
        )

        # Parse response using standard Pydantic validation
        result = ReflectionResponse.model_validate_json(response.text)
        return result
    except Exception as e:
        _log_failure("Reflection analysis", e)
        raise _friendly_error(e) from e

def suggest_perspective(thought_text: str) -> str:
    """
    Takes a challenging reflection and offers a gentle, compassionate
    alternative perspective to encourage personal insight.
    Employs exponential backoff retries and fallback models.
    """
    if not thought_text or not thought_text.strip():
        return "Please enter a thought or reflection you'd like to explore from a new angle."

    if not client:
        logger.error("Perspective Shift skipped: Gemini client is not initialized.")
        raise _friendly_error()

    try:
        prompt = f"""
        You are ReflectPulse's Empathetic Journaling Mirror.
        A user has shared this challenging thought:
        "{thought_text.strip()}"

        Offer a gentle, compassionate alternative angle (2-3 sentences max).
        Follow these principles:
        1. Warmly validate their feelings with empathy and human understanding.
        2. Suggest a gentle, grounding perspective shift that highlights self-compassion and realistic hope.
        3. Avoid all clinical CBT jargon, diagnosis, or therapeutic framing.
        Keep the tone warm, friendly, and non-prescriptive.
        """

        response = generate_content_with_retry(
            client_instance=client,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.7,
                system_instruction=(
                    "You are an empathetic personal journaling companion offering gentle alternative angles.\n"
                    + CRISIS_INSTRUCTION
                ),
            ),
        )
        return _require_text(response)
    except Exception as e:
        _log_failure("Perspective Shift", e)
        raise _friendly_error(e) from e

# Backward-compatibility alias
reframe_thought = suggest_perspective

# --- Weekly AI Digest Synthesis Engine ---

def generate_weekly_digest(entries: List[Dict[str, Any]]) -> str:
    """
    Aggregates journal entries from the past week and generates a cohesive,
    reflective weekly digest summarizing mood trends, key themes, progress,
    and recommended reflective prompt exercises.
    Utilizes exponential backoff retries and fallback models.
    """
    if not client:
        logger.error("Weekly digest skipped: Gemini client is not initialized.")
        raise _friendly_error()
    
    if not entries:
        return "No journal entries found for this week to generate a digest."

    try:
        # Create a textual representation of the past week's entries
        entries_summary = []
        for i, entry in enumerate(entries):
            date_str = str(entry.get("created_at"))[:10]
            entries_summary.append(
                f"Entry #{i+1} ({date_str}):\n"
                f"- Summary: {entry.get('summary', 'N/A')}\n"
                f"- Mood Category: {entry.get('mood_category', 'N/A')} (Score: {entry.get('mood_score', 'N/A')}/10)\n"
                f"- Theme Tags: {', '.join(entry.get('theme_tags', []))}\n"
                f"- Content excerpt: {str(entry.get('content', ''))[:300]}..."
            )
        
        entries_text = "\n\n".join(entries_summary)

        prompt = f"""
        You are ReflectPulse's Master Analyst. Your task is to synthesize the following journal entries from the past week into a beautiful, personalized Weekly Reflective Digest.
        
        Your response must be written in elegant Markdown and follow this layout:
        
        # Weekly Reflective Digest 🌌
        
        ### 📈 Mood Trajectory & Synthesis
        (Summarize the emotional flow of the week, analyzing mood score changes and emotional progression. Be encouraging.)
        
        ### 🔍 Recurring Themes & Core Topics
        (Discuss the major themes and areas of life that occupied the user's mind, such as work, health, relationships, or personal growth.)
        
        ### 🌱 Progress & Key Insights
        (Highlight moments of breakthrough, gratitude, self-awareness, or emotional resilience shown in their writings.)
        
        ### 🧩 Recommended Reflection Exercise
        (Offer one tailored, deep reflective prompt or creative journaling exercise based on their week's trends to write about next.)
        
        ---
        Here are the user's entries:
        {entries_text}
        """

        response = generate_content_with_retry(
            client_instance=client,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.6,
                system_instruction=(
                    "You are an empathetic, expert coach. Format with professional layout, "
                    "using clean bullet points and emoji highlights.\n" + CRISIS_INSTRUCTION
                ),
            ),
        )
        return _require_text(response)
    except Exception as e:
        _log_failure("Weekly digest", e)
        raise _friendly_error(e) from e
