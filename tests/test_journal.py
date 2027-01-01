"""Reopening, updating and deleting reflections."""
from unittest.mock import MagicMock, patch

import firestore_service
import gemini_service as gs
import pytest
from conftest import ENTRY

ANALYSIS = gs.ReflectionResponse(
    summary="s", mood_category="Joy", mood_score=8, theme_tags=["Work"], reflection_prompt="?"
)


def save(at, analysis=ANALYSIS):
    with patch.object(gs, "analyze_reflection", return_value=analysis):
        next(b for b in at.button if "Synthesize" in b.label).click().run()


def reopen(app):
    app.at.run()
    app.at.button(key="open_chat_e1").click().run()
    assert not app.at.exception


def test_history_starts_at_first_user_message_and_ends_with_a_reply():
    history = gs.build_chat_history([
        {"role": "model", "content": "welcome"}, {"role": "user", "content": "a"},
        {"role": "model", "content": "b"}, {"role": "user", "content": "unanswered"},
    ])
    assert [(c.role, c.parts[0].text) for c in history] == [("user", "a"), ("model", "b")]
    assert gs.build_chat_history([{"role": "model", "content": "welcome"}]) == []


def test_real_sdk_accepts_the_history():
    from google import genai
    with patch.object(gs, "client", genai.Client(api_key="fake")):
        chat = gs.create_chat_session(ENTRY["chat_transcript"] + [{"role": "model", "content": "ok"}])
    assert [c.role for c in chat.get_history()] == ["user", "model"]


def test_reopening_starts_a_chat_with_that_history(app):
    app.at.run()
    before = app.create_chat.call_count
    app.at.button(key="open_chat_e1").click().run()
    assert app.create_chat.call_count == before + 1
    assert app.create_chat.call_args.args[0] == ENTRY["chat_transcript"]


def test_saving_a_reopened_reflection_updates_it(app):
    reopen(app)
    app.at.chat_input[0].set_value("more").run()
    save(app.at)
    app.create.assert_not_called()
    user_id, entry_id, doc = app.update.call_args.args
    assert (user_id, entry_id, doc["title"]) == ("u1", "e1", ENTRY["title"])
    assert doc["has_audio"] and not doc["has_image"]
    assert "created_at" not in doc
    assert app.at.session_state["active_entry"] is None


def test_deleted_meanwhile_is_stored_again_with_original_date(app):
    reopen(app)
    app.update.return_value = False
    save(app.at)
    assert app.create.call_args.args[1]["created_at"] == ENTRY["created_at"]


def test_failed_update_never_creates_a_copy(app):
    reopen(app)
    app.update.side_effect = RuntimeError("down")
    save(app.at)
    app.create.assert_not_called()
    assert "couldn't save" in app.at.warning[0].value


def test_new_reflection_after_reopening_is_created(app):
    reopen(app)
    app.at.button(key="gemini_new_entry_btn").click().run()
    app.at.chat_input[0].set_value("fresh").run()
    save(app.at)
    app.update.assert_not_called()
    doc = app.create.call_args.args[1]
    assert "Reflection •" in doc["title"] and not doc["has_audio"]


def test_old_plain_text_reflections_open(app):
    app.entries[0].update(chat_transcript=[], content="AI: hi\nUser: one\ntwo\nAI: ok")
    reopen(app)
    assert app.at.session_state["chat_history"] == [
        {"role": "model", "content": "hi"}, {"role": "user", "content": "one\ntwo"},
        {"role": "model", "content": "ok"},
    ]


def test_delete_asks_first(app):
    app.at.run()
    app.at.button(key="sb_del_e1").click().run()
    app.delete.assert_not_called()
    # AppTest reruns the whole page, not only the dialog, so press both buttons at once
    app.at.button(key="sb_del_e1").click()
    app.at.button(key="delete_confirm_btn").click().run()
    app.delete.assert_called_once_with("u1", "e1")


def test_load_failure_is_friendly(app):
    with patch.object(firestore_service, "get_journal_entries", side_effect=RuntimeError("SECRET")):
        app.at.run()
    assert not app.at.exception
    assert "couldn't load" in app.at.warning[0].value and "SECRET" not in app.at.warning[0].value


def fake_db(data):
    doc = MagicMock()
    doc.get.return_value.exists = data is not None
    doc.get.return_value.to_dict.return_value = data
    db = MagicMock()
    db.collection.return_value.document.return_value.collection.return_value.document.return_value = doc
    return db, doc


@pytest.mark.parametrize("call", [
    lambda: firestore_service.update_journal_entry("u1", "e1", {"title": "x"}),
    lambda: firestore_service.delete_journal_entry("u1", "e1"),
])
def test_other_users_entries_are_refused(call):
    db, doc = fake_db({"user_id": "someone-else"})
    with patch.object(firestore_service, "db", db), pytest.raises(PermissionError):
        call()
    doc.update.assert_not_called()
    doc.delete.assert_not_called()
    db, doc = fake_db(None)
    with patch.object(firestore_service, "db", db):
        assert call() is False
