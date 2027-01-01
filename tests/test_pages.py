"""Insights, Perspective Shift and Settings."""
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from dainandini.core import analytics
from dainandini.services import gemini_service as gs
from dainandini.ui.screens import login

IST = ZoneInfo("Asia/Kolkata")


def page_html(at):
    return "".join(m.value for m in at.markdown if m.allow_html)


def made(days_ago, **fields):
    day = datetime.now(IST).date() - timedelta(days=days_ago)
    return {"id": f"d{days_ago}", "entry_date": day.isoformat(), "created_at": datetime.now(IST), **fields}


def test_insights_numbers(app):
    app.entries[:] = [made(0, mood=2, mood_score=10, theme_tags=["work"]), made(1, mood_score=8, theme_tags=["Work", "Rest"]),
                      made(3), made(9, mood=5)]
    assert analytics.average_mood(app.entries) == (2 + 4 + 5) / 3
    app.at.run()
    app.at.button(key="nav_insights").click().run()
    page = page_html(app.at)
    for text in ("2 days</strong>", "4</strong>", "3.7 / 5", "<span>Work</span><b>2</b>", 'height:52px', 'height:104px'):
        assert text in page
    assert "You wrote 3 entries" in "".join(m.value for m in app.at.markdown)


def test_insights_without_entries(app):
    app.entries.clear()
    app.at.run()
    app.at.button(key="nav_insights").click().run()
    assert not app.at.exception
    assert "0 days" in page_html(app.at) and "No themes yet" in page_html(app.at)
    assert app.at.button(key="digest_btn").disabled


def test_perspective_can_be_added_to_the_journal(app):
    app.at.run()
    app.at.button(key="nav_perspective").click().run()
    app.at.text_area(key="shift_thought").set_value("I am behind")
    with patch.object(gs, "suggest_perspective", return_value="One step is enough.") as ask:
        app.at.button(key="shift_btn").click().run()
    ask.assert_called_once()
    app.at.button(key="shift_add_btn").click().run()
    assert app.at.session_state["page"] == "journal"
    assert not app.chat.send_message.called  # it waits in the composer until the user sends it
    assert "draft" not in app.at.session_state


def test_perspective_failure_is_friendly(app):
    app.at.run()
    app.at.button(key="nav_perspective").click().run()
    app.at.text_area(key="shift_thought").set_value("I am behind")
    with patch.object(gs, "suggest_perspective", side_effect=gs.AIServiceError("Busy.")):
        app.at.button(key="shift_btn").click().run()
    assert app.at.warning[0].value == "Busy."


def test_settings(app):
    app.at.run()
    app.at.button(key="account").click().run()
    assert login.PRIVACY_TEXT.strip() in [m.value for m in app.at.markdown]
    app.at.button(key="account").click()
    app.at.button(key="delete_all_btn").click().run()
    assert app.at.text_input(key="delete_all_text")


def test_sign_out_warns_about_unsaved_messages(app):
    app.at.run()
    app.at.chat_input[0].set_value("unsaved").run()
    app.at.button(key="account").click().run()
    app.at.button(key="account").click()  # AppTest reruns the whole page, not only the dialog
    app.at.button(key="sign_out_btn").click().run()
    assert app.at.button(key="leave_confirm_btn")
    app.at.session_state["dialog"] = ("leave", {"action": "sign_out"})
    app.at.button(key="leave_confirm_btn").click().run()
    assert app.at.button(key="google_signin_btn")
    assert "chat_history" not in app.at.session_state
