"""Step 1 checks: crisis text, safe HTML, friendly errors, no invented analysis.

Gemini and Firestore are faked, so no real service or secret is used.
Run with: python -m pytest tests
"""
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Keep module imports away from real Google services
with patch("google.cloud.secretmanager.SecretManagerServiceClient", side_effect=RuntimeError("offline")), \
     patch("firebase_admin.initialize_app"), \
     patch("firebase_admin.firestore.client", return_value=MagicMock()):
    import auth
    import firestore_service
    import gemini_service as gs

from streamlit.testing.v1 import AppTest
from ui_safety import safe_image_url, safe_multiline, safe_text

SECRET = "SECRET-INTERNAL-DETAIL"
XSS = "<img src=x onerror=alert(1)>"
HISTORY = [{"role": "user", "content": "hello"}]


def test_crisis_numbers_in_order_everywhere():
    for text in (gs.SECURITY_CONSTITUTION, gs.CRISIS_INSTRUCTION):
        spots = [text.index(n) for n in ("14416", "1-800-891-4416", "988 (", "112 in India")]
        assert spots == sorted(spots)


@pytest.mark.parametrize("call", [
    lambda: gs.suggest_perspective("sad"),
    lambda: gs.generate_weekly_digest([{"summary": "x"}]),
])
def test_perspective_and_digest_send_crisis_instruction(call):
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(text="ok")
    with patch.object(gs, "client", client):
        assert call() == "ok"
    config = client.models.generate_content.call_args.kwargs["config"]
    assert "14416" in config.system_instruction


def test_safe_helpers():
    assert "<" not in safe_text(XSS) and "<" not in safe_multiline(XSS)
    assert safe_multiline("a\n\nb") == "a<br><br>b"
    assert safe_image_url("https://x.com/a.png") == "https://x.com/a.png"
    assert '"' not in safe_image_url('https://x.com/a" onerror="alert(1)')
    for bad in ("javascript:alert(1)", "http://x.com/a", "data:text/html,x", "", None):
        assert safe_image_url(bad) == ""


@pytest.mark.parametrize("call", [
    lambda: gs.suggest_perspective("sad"),
    lambda: gs.generate_weekly_digest([{"summary": "x"}]),
    lambda: gs.analyze_reflection(HISTORY),
])
@pytest.mark.parametrize("client", [None, "broken"])
def test_ai_failures_raise_safe_errors(call, client):
    if client == "broken":
        client = MagicMock()
        client.models.generate_content.side_effect = ValueError(SECRET)
    with patch.object(gs, "client", client), pytest.raises(gs.AIServiceError) as err:
        call()
    assert SECRET not in str(err.value)


def test_bad_analysis_is_not_logged_with_content(caplog):
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(text='{"summary": {"x": "PRIVATE-DIARY"}}')
    with patch.object(gs, "client", client), pytest.raises(gs.AIServiceError):
        gs.analyze_reflection(HISTORY)
    assert "Reflection analysis failed" in caplog.text
    assert "PRIVATE-DIARY" not in caplog.text


def test_chat_retries_then_fails_safely():
    chat = MagicMock()
    chat.send_message.side_effect = RuntimeError(f"503 {SECRET}")
    with patch.object(gs.time, "sleep"), pytest.raises(gs.AIServiceError) as err:
        gs.send_chat_message(chat, "hi")
    assert chat.send_message.call_count == 3
    assert str(err.value) == gs.USER_FACING_BUSY_MESSAGE


def test_dev_login_never_enabled_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    with patch.object(auth, "IS_PRODUCTION", True):
        assert not auth.is_dev_login_enabled()
    with patch.object(auth, "IS_PRODUCTION", False):
        assert auth.is_dev_login_enabled()


# --- Whole-app checks ---

ENTRY = {
    "id": "e1", "title": "T", "mood_category": XSS, "mood_score": 5, "summary": "s",
    "theme_tags": ["Work"], "created_at": datetime.now(timezone.utc),
    "chat_transcript": [{"role": "model", "content": "hi"}, {"role": "user", "content": "yo"}],
}


@pytest.fixture
def app():
    chat = MagicMock()
    chat.send_message.return_value = SimpleNamespace(text="AI reply")
    with patch.object(firestore_service, "get_journal_entries", return_value=[dict(ENTRY)]), \
         patch.object(firestore_service, "create_journal_entry") as create, \
         patch.object(gs, "create_chat_session", return_value=chat):
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
        at.session_state["authenticated"] = True
        at.session_state["user"] = {
            "id": "u1", "email": XSS, "name": XSS, "picture": 'https://x.com/a" onerror="alert(1)',
        }
        yield SimpleNamespace(at=at, chat=chat, create=create)


def html_of(at):
    return "\n".join(m.value for m in at.markdown if m.allow_html)


def test_app_escapes_user_values(app):
    app.at.run()
    assert not app.at.exception
    page = html_of(app.at)
    assert XSS not in page and "<img src=x" not in page and 'a" onerror' not in page
    assert "&lt;img src=x" in page


def test_perspective_and_digest_escape_ai_text(app):
    app.at.run()
    with patch.object(gs, "suggest_perspective", return_value=XSS), \
         patch.object(gs, "generate_weekly_digest", return_value="# Digest\n" + XSS):
        app.at.text_area(key="sb_thought_in").set_value("sad")
        app.at.button(key="sb_reframe_btn").click().run()
        assert "Alternative Perspective" in html_of(app.at) and XSS not in html_of(app.at)
        next(b for b in app.at.button if "Weekly Digest" in b.label).click().run()
        assert any(XSS in m.value and not m.allow_html for m in app.at.markdown)
        assert XSS not in html_of(app.at)


def test_failed_chat_keeps_message_and_retry_works(app):
    app.at.run()
    app.chat.send_message.side_effect = ValueError(SECRET)
    app.at.chat_input[0].set_value("my thought").run()
    history = app.at.session_state["chat_history"]
    assert history[-1] == {"role": "user", "content": "my thought"}
    assert app.at.warning and SECRET not in str([w.value for w in app.at.warning])
    app.chat.send_message.side_effect = None
    app.at.button(key="chat_retry_btn").click().run()
    history = app.at.session_state["chat_history"]
    assert [m["content"] for m in history[-2:]] == ["my thought", "AI reply"]
    assert not app.at.warning


def save(at):
    next(b for b in at.button if "Synthesize" in b.label).click().run()


def test_failed_analysis_saves_nothing(app):
    app.at.run()
    app.at.chat_input[0].set_value("my thought").run()
    with patch.object(gs, "analyze_reflection", side_effect=gs.AIServiceError("Busy.")):
        save(app.at)
    app.create.assert_not_called()
    assert "isn't saved yet" in app.at.warning[0].value
    assert app.at.session_state["chat_history"][-1]["content"] == "AI reply"


def test_successful_save_still_works(app):
    app.at.run()
    app.at.chat_input[0].set_value("my thought").run()
    result = gs.ReflectionResponse(summary="s", mood_category="Joy", mood_score=8, theme_tags=["Work"], reflection_prompt="?")
    with patch.object(gs, "analyze_reflection", return_value=result):
        save(app.at)
    assert app.create.call_args.args[1]["mood_score"] == 8


def test_sign_in_failure_is_friendly(app):
    app.at.session_state["authenticated"] = False
    with patch("streamlit.login", side_effect=RuntimeError(SECRET)):
        app.at.run()
        app.at.button(key="google_signin_btn").click().run()
    assert not app.at.exception
    assert app.at.error[0].value == auth.SIGN_IN_ERROR_MESSAGE


class FakeStreamlit:
    """Just enough of `st` to test the Google identity hand-off."""

    def __init__(self, user):
        self.user = user
        self.session_state = type("State", (dict,), {
            "__setattr__": dict.__setitem__, "__getattr__": dict.__getitem__,
        })()
        self.error = MagicMock()
        self.logout = MagicMock()
        self.stop = MagicMock(side_effect=SystemExit)
        self.rerun = MagicMock(side_effect=SystemExit)


def test_google_user_keeps_the_same_firestore_id():
    fake = FakeStreamlit({"is_logged_in": True, "sub": "12345", "email": "A@B.com", "name": "A"})
    with patch.object(auth, "st", fake):
        assert auth.sync_google_user()
    assert fake.session_state["user"] == {"id": "12345", "email": "a@b.com", "name": "A", "picture": ""}


@pytest.mark.parametrize("user", [{}, {"is_logged_in": False}, {"is_logged_in": True, "email": "a@b.com"}])
def test_missing_google_identity_is_refused(user):
    fake = FakeStreamlit(user)
    with patch.object(auth, "st", fake):
        assert not auth.sync_google_user()
    assert "authenticated" not in fake.session_state


def test_sign_out_clears_session_and_cookie():
    fake = FakeStreamlit({"is_logged_in": True, "sub": "1"})
    fake.session_state["chat_history"] = ["private"]
    with patch.object(auth, "st", fake), pytest.raises(SystemExit):
        auth.logout_user()
    assert not fake.session_state
    fake.logout.assert_called_once()
