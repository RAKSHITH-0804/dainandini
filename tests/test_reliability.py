"""Model fallback, upload limits, configuration and deleting all data."""
import io
import tomllib
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from google import genai
from google.genai import types
from PIL import Image

import config
import firestore_service
import gemini_service as gs
from conftest import ROOT


class ApiError(Exception):
    def __init__(self, code):
        super().__init__(f"error {code}")
        self.code = code


def test_models_are_different():
    assert gs.PRIMARY_MODEL != gs.FALLBACK_MODEL


@pytest.mark.parametrize("code, tries", [(503, 3), (404, 1)])
def test_generation_falls_back(code, tries):
    def generate(model, **_):
        if model == gs.PRIMARY_MODEL:
            raise ApiError(code)
        return SimpleNamespace(text="from fallback")

    client = MagicMock()
    client.models.generate_content.side_effect = generate
    with patch.object(gs, "client", client), patch.object(gs.time, "sleep"):
        assert gs.suggest_perspective("sad") == "from fallback"
    assert client.models.generate_content.call_count == tries + 1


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


def upload(app, sizes):
    app.at.run()
    photos = next(u for u in app.at.get("file_uploader") if u.label == "Photos")
    photos.set_value([(f"{i}.png", b"x" * size, "image/png") for i, size in enumerate(sizes)])


@pytest.mark.parametrize("sizes, problem", [
    ([10], None), ([1] * 11, "at most 10"), ([16 * 1024 * 1024] * 4, "60MB"),
])
def test_attachment_limits(app, sizes, problem):
    with patch("streamlit.image"):
        upload(app, sizes)
        app.at.chat_input[0].set_value("look").run()
    assert not app.at.exception
    assert app.chat.send_message.called is (problem is None)
    if problem:
        assert problem in app.at.warning[0].value
        assert app.at.session_state["chat_history"][-1]["content"] == "look"


def test_secret_manager_is_skipped_without_a_project():
    with patch.object(config.secretmanager, "SecretManagerServiceClient") as client:
        assert config.get_secret(None, "GEMINI_API_KEY") is None
    client.assert_not_called()


def test_delete_all_needs_typed_confirmation(app):
    with patch.object(firestore_service, "delete_all_entries", return_value=1) as delete_all:
        app.at.run()
        app.at.button(key="delete_all_btn").click().run()
        # AppTest reruns the whole page, not only the dialog, so press both buttons at once
        app.at.button(key="delete_all_btn").click()
        app.at.button(key="delete_all_confirm_btn").click().run()
        delete_all.assert_not_called()
        app.at.text_input(key="delete_all_text").set_value("DELETE")
        app.at.button(key="delete_all_btn").click()
        app.at.button(key="delete_all_confirm_btn").click().run()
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
