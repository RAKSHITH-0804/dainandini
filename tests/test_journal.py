"""Writing, reopening, saving and deleting reflections."""
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from dainandini.core import entries
from dainandini.services import firestore_service, gemini_service as gs
import pytest
from conftest import ENTRY

IST = ZoneInfo("Asia/Kolkata")
ANALYSIS = gs.ReflectionResponse(
    summary="s", mood_category="Joy", mood_score=8, theme_tags=["Work"], reflection_prompt="?"
)


def today():
    return datetime.now(IST).date()


def save(at, analysis=ANALYSIS, title=None, place=None, day=None, mood=None):
    """Fill in and confirm the save dialog.

    AppTest reruns the whole page, not only the dialog, so the dialog is asked for on each run.
    """
    at.button(key="save_btn").click().run()
    assert at.text_input(key="save_title")
    if mood:
        at.session_state["dialog"] = ("save", {})
        at.session_state["save_mood"] = mood
    at.session_state["dialog"] = ("save", {})
    if title is not None:
        at.text_input(key="save_title").set_value(title)
    if place is not None:
        at.text_input(key="save_place").set_value(place)
    if day is not None:
        at.date_input(key="save_date").set_value(day)
    fake = {"side_effect": analysis} if isinstance(analysis, Exception) else {"return_value": analysis}
    with patch.object(gs, "analyze_reflection", **fake):
        at.button(key="save_confirm_btn").click().run()
    assert not at.exception


def write(app, text="my thought"):
    app.at.run()
    app.at.chat_input[0].set_value(text).run()


def reopen(app):
    app.at.run()
    app.at.button(key="open_e1").click().run()
    assert not app.at.exception


# --- Conversation ---

def test_empty_state_and_suggestions(app):
    app.at.run()
    assert "What’s on your mind" in "".join(m.value for m in app.at.markdown)
    app.at.button(key="chip_1").click().run()
    assert app.at.session_state["message"] == "I'm grateful for " or "draft" not in app.at.session_state
    assert not app.chat.send_message.called


def test_message_gets_a_reply(app):
    write(app)
    assert app.at.session_state["chat_history"] == [
        {"role": "user", "content": "my thought"}, {"role": "model", "content": "AI reply"}]
    assert app.at.session_state["dirty"]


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


# --- Reopening and saving ---

def test_reopened_entry_continues_with_its_own_history_and_no_automatic_reply(app):
    reopen(app)
    app.chat.send_message.assert_not_called()
    app.at.chat_input[0].set_value("more").run()
    assert app.create_chat.call_args.args[0] == ENTRY["chat_transcript"] + [{"role": "user", "content": "more"}]


def test_new_entry_is_saved_with_mood_place_and_date(app):
    write(app)
    yesterday = today() - timedelta(days=1)
    save(app.at, title="A day", place="Davangere", day=yesterday, mood=4)
    doc = app.create.call_args.args[1]
    assert (doc["title"], doc["place"], doc["entry_date"], doc["mood"]) == ("A day", "Davangere", yesterday.isoformat(), 4)
    assert doc["mood_score"] == 8 and not doc["has_audio"]
    assert app.at.session_state["active_entry"]["id"] == "new1" and not app.at.session_state["dirty"]


def test_saving_twice_updates_instead_of_duplicating(app):
    write(app)
    save(app.at)
    save(app.at)
    app.create.assert_called_once()
    assert app.update.call_args.args[1] == "new1"


def test_saving_a_reopened_entry_updates_it(app):
    reopen(app)
    save(app.at)
    app.create.assert_not_called()
    user_id, entry_id, doc = app.update.call_args.args
    assert (user_id, entry_id, doc["title"], doc["mood"]) == ("u1", "e1", ENTRY["title"], None)
    assert doc["entry_date"] == entries.entry_day(ENTRY, IST).isoformat()
    assert doc["has_audio"] and not doc["has_image"] and "created_at" not in doc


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


def test_saved_without_gemini_and_nothing_invented(app):
    write(app)
    save(app.at, analysis=gs.AIServiceError("down"))
    doc = app.create.call_args.args[1]
    assert not {"mood_score", "mood_category", "summary", "theme_tags"} & doc.keys()
    assert entries.entry_mood(doc) is None
    assert "without AI insights" in app.at.toast[0].value


def test_nothing_to_save(app):
    app.at.run()
    app.at.button(key="save_btn").click().run()
    assert "Send a message" in app.at.toast[0].value
    app.create.assert_not_called()


def test_old_plain_text_entries_open(app):
    app.entries[0].update(chat_transcript=[], content="AI: hi\nUser: one\ntwo\nAI: ok")
    reopen(app)
    assert app.at.session_state["chat_history"] == [
        {"role": "model", "content": "hi"}, {"role": "user", "content": "one\ntwo"},
        {"role": "model", "content": "ok"},
    ]


# --- Leaving unsaved messages ---

def test_unsaved_messages_need_confirmation(app):
    write(app)
    app.at.button(key="open_e1").click().run()
    assert app.at.button(key="leave_confirm_btn")
    assert app.at.session_state["chat_history"][0]["content"] == "my thought"
    app.at.button(key="open_e1").click()
    app.at.button(key="leave_confirm_btn").click().run()
    assert app.at.session_state["active_entry"]["id"] == "e1" and not app.at.session_state["dirty"]


def test_other_pages_keep_the_conversation(app):
    write(app)
    app.at.button(key="nav_insights").click().run()
    app.at.button(key="back_btn").click().run()
    assert app.at.session_state["chat_history"][0]["content"] == "my thought"


# --- Deleting ---

def test_delete_asks_first(app):
    reopen(app)
    app.at.button(key="delete_btn").click().run()
    app.delete.assert_not_called()
    app.at.button(key="delete_btn").click()
    app.at.button(key="delete_confirm_btn").click().run()
    app.delete.assert_called_once_with("u1", "e1")
    assert app.at.session_state["active_entry"] is None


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


# --- Reading entries ---

def test_history_groups():
    now = today()
    made = [{"id": d, "entry_date": (now - timedelta(days=d)).isoformat()} for d in (0, 1, 7, 8)]
    groups = {name: [e["id"] for e in items] for name, items in entries.grouped(made, now, IST)}
    assert groups == {"Today": [0], "Previous 7 days": [1, 7], "Older": [8]}


@pytest.mark.parametrize("entry, mood", [
    ({"mood": 2, "mood_score": 9}, 2), ({"mood": None, "mood_score": 9}, 5), ({"mood_score": 1}, 1),
    ({"mood_score": 7}, 4), ({"mood_score": 10}, 5), ({}, None), ({"mood": 9, "mood_score": None}, None),
])
def test_chosen_mood_wins_over_the_ai_score(entry, mood):
    assert entries.entry_mood(entry) == mood


def test_composer_is_large_only_on_the_empty_page(app):
    """A fixed height gives the large layout. "content" is one line that grows."""
    import streamlit as st
    with patch.object(st, "chat_input", wraps=st.chat_input) as composer:
        write(app)
    heights = [(call.args[0], call.kwargs["height"]) for call in composer.call_args_list]
    assert set(heights) == {("Tell me about your day…", 90), ("Write a reply…", "content")}


def test_the_full_app_has_nothing_from_the_demo(app):
    app.at.run()
    assert not {"about_demo_btn", "view_demo_btn"} & {b.key for b in app.at.button}
