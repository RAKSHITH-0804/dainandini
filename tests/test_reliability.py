"""Model fallback, upload limits, configuration and deleting all data."""
import io
import threading
import time
import tomllib
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest
from google import genai
from google.genai import types
from PIL import Image

from dainandini.core import config
from dainandini.services import conversation, firestore_service, gemini_service as gs, prompts
from conftest import ROOT


class ApiError(Exception):
    def __init__(self, code):
        super().__init__(f"error {code}")
        self.code = code


def test_models():
    assert (gs.PRIMARY_MODEL, gs.FALLBACK_MODEL) == ("gemini-3.5-flash-lite", "gemini-3.6-flash")


@pytest.mark.parametrize("error", [ApiError(503), ApiError(429), ApiError(504), ApiError(404), httpx.ReadTimeout("slow")])
def test_each_model_gets_one_attempt(error):
    client = MagicMock()
    client.models.generate_content.side_effect = [error, SimpleNamespace(text="from fallback")]
    with patch.object(gs, "client", client):
        assert gs.suggest_perspective("sad") == "from fallback"
    assert [c.kwargs["model"] for c in client.models.generate_content.call_args_list] == [gs.PRIMARY_MODEL, gs.FALLBACK_MODEL]


def limits(call):
    options = call.kwargs["config"].http_options
    return options.timeout, options.retry_options.attempts


def test_time_limits_are_longer_with_files():
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(text=ANALYSIS_JSON)
    chat = MagicMock()
    chat.send_message.return_value = SimpleNamespace(text="ok")
    with patch.object(gs, "client", client):
        gs.analyze_reflection([{"role": "user", "content": "a"}])
        gs.analyze_reflection([{"role": "user", "content": "a"}], image_files=[(PNG, "image/png")])
        gs.send_chat_message(chat, "a")
        gs.send_chat_message(chat, "a", audio_files=[(b"x", "audio/wav")])
    assert [limits(c) for c in client.models.generate_content.call_args_list] == [(15000, 1), (60000, 1)]
    assert [limits(c) for c in chat.send_message.call_args_list] == [(15000, 1), (60000, 1)]
    assert chat.send_message.call_args.kwargs["config"].system_instruction == prompts.CHAT_INSTRUCTION


def test_slow_gemini_really_times_out(monkeypatch):
    """The real SDK against a local server that is too slow for the first model."""
    asked = []

    class Slow(BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append(self.path)
            self.rfile.read(int(self.headers["Content-Length"]))
            if gs.PRIMARY_MODEL in self.path:
                time.sleep(3)
                return
            body = b'{"candidates": [{"content": {"role": "model", "parts": [{"text": "made it"}]}}]}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(gs, "TEXT_TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(gs, "client", genai.Client(api_key="fake", http_options=types.HttpOptions(
        base_url=f"http://127.0.0.1:{server.server_port}")))
    started = time.monotonic()
    assert gs.send_chat_message(gs.create_chat_session(), "hi") == "made it"
    assert time.monotonic() - started < 2.5 and len(asked) == 2
    server.shutdown()


def test_bad_requests_do_not_fall_back():
    client = MagicMock()
    client.models.generate_content.side_effect = ApiError(400)
    with patch.object(gs, "client", client), pytest.raises(gs.AIServiceError):
        gs.suggest_perspective("sad")
    assert client.models.generate_content.call_count == 1


def test_chat_falls_back_and_remembers_the_exchange():
    """Uses the real SDK chat classes, with only the network call faked."""
    client = genai.Client(api_key="fake")
    seen = []

    def generate(model, contents, config):
        seen.append((model, len(contents)))
        if model == gs.PRIMARY_MODEL and len(contents) == 3:
            raise ApiError(404)
        return types.GenerateContentResponse(candidates=[types.Candidate(
            content=types.Content(role="model", parts=[types.Part(text=f"reply {len(contents)}")]))])

    with patch.object(gs, "client", client), \
         patch.object(type(client.models), "generate_content", side_effect=generate, create=True), \
         patch.object(type(client.models), "_generate_content", create=True):
        chat = gs.create_chat_session()
        assert gs.send_chat_message(chat, "one") == "reply 1"
        assert gs.send_chat_message(chat, "two") == "reply 3"
        assert gs.send_chat_message(chat, "three") == "reply 5"
    assert seen == [(gs.PRIMARY_MODEL, 1), (gs.PRIMARY_MODEL, 3), (gs.FALLBACK_MODEL, 3), (gs.PRIMARY_MODEL, 5)]
    assert [c.parts[0].text for c in chat.get_history()] == ["one", "reply 1", "two", "reply 3", "three", "reply 5"]


@pytest.mark.parametrize("image_format", ["GIF", "BMP", "HEIF"])
def test_other_images_become_jpeg(image_format):
    buffer = io.BytesIO()
    Image.new("RGB", (16, 16), "red").save(buffer, format=image_format)
    data, mime = gs.prepare_image_for_gemini(buffer.getvalue(), f"image/{image_format.lower()}")
    assert mime == "image/jpeg" and Image.open(io.BytesIO(data)).format == "JPEG"


def test_upload_limit_fits_cloud_run():
    settings = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert settings["server"]["maxUploadSize"] < 32


def png():
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buffer, format="PNG")
    return buffer.getvalue()


PNG = png()
ANALYSIS_JSON = gs.ReflectionResponse(
    summary="s", mood_category="Joy", mood_score=8, theme_tags=["Work"], reflection_prompt="?").model_dump_json()


def file(name, size=1, mime="image/png", data=PNG):
    return SimpleNamespace(name=name, size=size, type=mime, getvalue=lambda: data)


@pytest.mark.parametrize("files, problem", [
    ([file("a.PNG"), file("b.m4a")], ""),
    ([file("a.png")] * 11, "at most 10"),
    ([file("a.mp3")] * 11, "at most 10"),
    ([file("a.png")] * 10 + [file("a.mp3")] * 10, ""),
    ([file("a.png", 16 * 1024 * 1024)] * 4, "60MB"),
    ([file("a.png"), file("bad.heic", data=b"x")], "bad.heic"),
])
def test_attachment_limits(files, problem):
    found = conversation.attachment_problem(files)
    assert problem in found and bool(found) == bool(problem)


@pytest.fixture
def state(monkeypatch):
    """A conversation without a running page."""
    fake = SimpleNamespace(session_state=SimpleNamespace())
    monkeypatch.setattr(conversation, "st", fake)
    conversation.start()
    return fake.session_state


def test_rejected_attachments_keep_the_words(state):
    conversation.add_message("my words", [file("a.png")] * 11)
    assert state.chat_history == [] and state.draft == "my words" and state.attachment_error


def test_attachments_are_sent_to_gemini_but_never_stored(state):
    conversation.add_message("", [file("a.png"), file("b.m4a", mime="audio/mp4"), file("c.wav", mime="audio/wav")])
    assert state.chat_history[0]["content"] == "Shared 1 photo and 2 voice notes."
    with patch.object(gs, "create_chat_session"), patch.object(gs, "send_chat_message", return_value="ok") as send:
        conversation.write_reply()
    assert send.call_args.kwargs["image_files"] == [(PNG, "image/png")]
    assert send.call_args.kwargs["audio_files"] == [(PNG, "audio/mp4"), (PNG, "audio/wav")]

    with patch.object(gs, "analyze_reflection", side_effect=gs.AIServiceError("down")) as analyze, \
         patch.object(firestore_service, "create_journal_entry", return_value="n1") as create:
        conversation.save("u1", "T", "", date(2026, 9, 6), None)
    assert analyze.call_args.kwargs["image_files"] == [(PNG, "image/png")]
    doc = create.call_args.args[1]
    assert doc["has_audio"] and doc["has_image"]
    assert all(set(m) == {"role", "content"} for m in doc["chat_transcript"])


def test_secret_manager_is_skipped_without_a_project():
    with patch.object(config.secretmanager, "SecretManagerServiceClient") as client:
        assert config.get_secret(None, "GEMINI_API_KEY") is None
    client.assert_not_called()


def test_delete_all_needs_typed_confirmation(app):
    def press(text):
        # AppTest reruns the whole page, not only the dialog, so ask for the dialog each time
        app.at.session_state["dialog"] = ("delete_all", {})
        app.at.run()
        app.at.session_state["dialog"] = ("delete_all", {})
        app.at.text_input(key="delete_all_text").set_value(text)
        app.at.button(key="delete_all_confirm_btn").click().run()

    with patch.object(firestore_service, "delete_all_entries", return_value=1) as delete_all:
        press("delete")
        delete_all.assert_not_called()
        press("DELETE")
        delete_all.assert_called_once_with("u1")


def test_delete_all_removes_only_this_users_entries():
    docs = [SimpleNamespace(reference=i) for i in range(5)]
    journals = MagicMock()
    journals.limit.return_value.get.side_effect = [docs[:3], docs[3:], []]
    db = MagicMock()
    db.collection.return_value.document.return_value.collection.return_value = journals
    with patch.object(firestore_service, "db", db):
        assert firestore_service.delete_all_entries("u1") == 5
        db.collection.return_value.document.assert_called_once_with("u1")
        with pytest.raises(ValueError):
            firestore_service.delete_all_entries(" ")
    assert [c.args[0] for c in db.batch.return_value.delete.call_args_list] == [0, 1, 2, 3, 4]
    assert db.batch.return_value.commit.call_count == 2


@pytest.mark.parametrize("name", [".dockerignore", ".gcloudignore"])
def test_secrets_stay_out_of_builds(name):
    ignored = (ROOT / name).read_text(encoding="utf-8").split()
    assert {".env", ".env.*", "*.json", ".streamlit/secrets.toml", "venv", "Testing"} <= set(ignored)


def test_digest_tells_gemini_whose_mood_it_is():
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(text="ok")
    week = [{"mood": 2, "mood_score": 9}, {"mood_score": 9}, {"theme_tags": None}]
    with patch.object(gs, "client", client):
        gs.generate_weekly_digest(week)
    prompt = client.models.generate_content.call_args.kwargs["contents"]
    assert "Low, 2 of 5 (chosen by the user)" in prompt
    assert "Great, 5 of 5 (estimated by AI)" in prompt and "Mood: not known" in prompt


def test_a_message_can_be_sent_again_without_its_attachments(state):
    conversation.add_message("look", [file("a.png")])
    with patch.object(gs, "create_chat_session"), patch.object(gs, "send_chat_message", side_effect=gs.AIServiceError("no")):
        conversation.write_reply()
    assert state.chat_error == "no" and conversation.has_unanswered_files()
    conversation.drop_unanswered_files()
    assert state.chat_history == [{"role": "user", "content": "look"}]
