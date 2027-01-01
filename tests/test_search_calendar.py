"""Searching entries and the month view."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from dainandini.core import entries
from dainandini.ui.screens import calendar_page

IST = ZoneInfo("Asia/Kolkata")
LAKE = {"id": "a", "title": "Walk by the lake", "place": "Davangere", "chat_transcript": [
    {"role": "user", "content": "I put my phone away"}, {"role": "model", "content": "SECRETREPLY"}]}
WORK = {"id": "b", "title": "Work", "location_tag": "Campus", "content": "User: old plain text"}


@pytest.mark.parametrize("query, found", [
    ("", ["a", "b"]), ("LAKE", ["a"]), ("phone walk", ["a"]), ("davangere", ["a"]), ("campus", ["b"]),
    ("plain", ["b"]), ("secretreply", []), ("nothing", []),
])
def test_search_title_text_and_place(query, found):
    assert [e["id"] for e in entries.search([LAKE, WORK], query)] == found


def today():
    return datetime.now(IST).date()


def test_search_opens_an_entry(app):
    app.at.run()
    app.at.button(key="search_btn").click().run()
    assert app.at.button(key="found_e1")
    app.at.session_state["dialog"] = ("search", {})
    app.at.text_input(key="search_text").set_value("no such thing").run()
    assert "Nothing found." in [c.value for c in app.at.caption]
    app.at.session_state["dialog"] = ("search", {})
    app.at.text_input(key="search_text").set_value("yo").run()
    app.at.session_state["dialog"] = ("search", {})
    app.at.button(key="found_e1").click().run()
    assert app.at.session_state["active_entry"]["id"] == "e1"


def test_faces_use_the_newest_mood_of_each_day():
    made = [{"entry_date": "2026-09-05"}, {"entry_date": "2026-09-05", "mood": 2}, {"entry_date": "2026-09-05", "mood": 5},
            {"entry_date": "2026-09-07"}, {"entry_date": "2026-08-05", "mood": 1}]
    assert calendar_page._month_faces(made, date(2026, 9, 1), IST) == {date(2026, 9, 5): 2, date(2026, 9, 7): None}


def test_calendar_moves_between_months_and_blocks_the_future(app):
    app.at.run()
    app.at.button(key="nav_calendar").click().run()
    tomorrow = today() + timedelta(days=1)
    if tomorrow.month == today().month:
        assert app.at.button(key=f"day_{tomorrow.day}").disabled
    app.at.button(key="cal_next").click().run()
    assert app.at.button(key="day_1").disabled
    with pytest.raises(KeyError):
        app.at.button(key="cal_new")
    for _ in range(13):
        app.at.button(key="cal_prev").click().run()
    chosen = app.at.session_state["calendar_day"]
    assert (chosen.year * 12 + chosen.month) == today().year * 12 + today().month - 12
    assert not app.at.exception


def test_calendar_opens_an_entry_and_starts_one_for_a_past_day(app):
    app.at.run()
    app.at.button(key="nav_calendar").click().run()
    app.at.button(key="day_e1").click().run()
    assert app.at.session_state["active_entry"]["id"] == "e1" and app.at.session_state["page"] == "journal"

    app.at.button(key="nav_calendar").click().run()
    app.at.button(key="cal_prev").click().run()
    chosen = app.at.session_state["calendar_day"]
    app.at.button(key="cal_new").click().run()
    assert app.at.session_state["new_entry_day"] == chosen
    app.at.chat_input[0].set_value("late entry").run()
    app.at.button(key="save_btn").click().run()
    assert app.at.date_input(key="save_date").value == chosen
