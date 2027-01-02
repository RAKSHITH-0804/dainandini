"""The public demo: works without any setting or service, and can't change anything."""
import os
import subprocess
import sys
from datetime import date
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from dainandini.core import config, entries
from dainandini.services import firestore_service, gemini_service as gs
from dainandini.demo import content as demo
from dainandini.ui import theme
from conftest import ROOT


@pytest.fixture
def at():
    refuse = {"side_effect": AssertionError("the demo must not call this")}
    services = [(firestore_service, n) for n in (
        "get_journal_entries", "create_journal_entry", "update_journal_entry", "delete_journal_entry", "delete_all_entries",
    )] + [(gs, n) for n in (
        "create_chat_session", "send_chat_message", "analyze_reflection", "suggest_perspective", "generate_weekly_digest",
    )]
    with patch.object(config, "DEMO_MODE", True), patch.object(firestore_service, "db", None), \
         patch.object(theme, "sync_browser"), patch("streamlit.login", **refuse):
        patches = [patch.object(module, name, **refuse) for module, name in services]
        for p in patches:
            p.start()
        yield AppTest.from_file(str(ROOT / "dainandini" / "app.py"), default_timeout=30).run()
        for p in patches:
            p.stop()


def text(at):
    return "\n".join(m.value for m in at.markdown)


def check_read_only(at):
    assert not at.exception
    in_conversation = at.session_state["page"] == "journal" and at.session_state["chat_history"]
    assert (demo.NOTE if in_conversation else demo.BANNER) in text(at)
    assert not (in_conversation and at.chat_input)
    keys = {b.key for b in at.button}
    assert not keys & {"save_btn", "delete_btn", "delete_all_btn", "sign_out_btn", "cal_new", "shift_add_btn", "google_signin_btn"}
    assert all(w.disabled for w in [*at.chat_input, *at.text_area, *at.text_input])
    assert not at.get("file_uploader") and not at.date_input


def test_every_screen_is_read_only(at):
    check_read_only(at)
    for page in ("nav_insights", "nav_perspective", "nav_calendar"):
        at.button(key=page).click().run()
        check_read_only(at)
    at.button(key="open_demo2").click().run()
    check_read_only(at)
    at.button(key="account").click().run()
    check_read_only(at)
    assert "read-only demo" in text(at)


def test_every_reply_is_labelled(at):
    at.button(key="open_demo1").click().run()
    replies = [m for m in at.session_state["chat_history"] if m["role"] == "model"]
    assert len(replies) == 2 and text(at).count(demo.SAMPLE) == 2
    at.button(key="nav_perspective").click().run()
    at.button(key="shift_btn").click().run()
    assert demo.SAMPLE in text(at) and "further ahead" in at.text_area[0].value
    at.button(key="nav_insights").click().run()
    at.button(key="digest_btn").click().run()
    assert demo.SAMPLE in text(at) and "call with Amma" in text(at)
    assert "Found by Gemini" not in text(at)


def test_search_and_calendar_and_chips(at):
    at.button(key="search_btn").click().run()
    assert at.button(key="found_demo0")
    at.session_state["dialog"] = ("search", {})
    at.session_state["search_sample"] = "Hampi"
    at.run()
    assert [b.key for b in at.button if b.key.startswith("found_")] == ["found_demo27"]
    at.button(key="nav_calendar").click().run()
    at.button(key="day_demo0").click().run()
    assert at.session_state["active_entry"]["title"] == "Rain on the terrace"
    at.button(key="new_btn").click().run()
    at.button(key="chip_1").click().run()
    assert at.session_state["active_entry"]["title"] == "Long call with Amma"


def test_every_sample_search_finds_something():
    made = demo.entries(date(2026, 9, 6))
    assert all(entries.search(made, word) for word in demo.SAMPLE_SEARCHES)
    assert made[1]["entry_date"] == "2026-09-05" and len({e["id"] for e in made}) == len(made)


@pytest.mark.parametrize("value, on", [("true", True), ("1", True), ("False", False), ("", False), ("no", False)])
def test_setting_from_the_environment(monkeypatch, value, on):
    monkeypatch.setenv("DEMO_MODE", value)
    assert config.is_demo_mode() is on


@pytest.mark.parametrize("value", [True, "true"])
def test_setting_from_streamlit_secrets(monkeypatch, value):
    monkeypatch.delenv("DEMO_MODE", raising=False)
    assert not config.is_demo_mode()
    with patch.object(config.st, "secrets", {"DEMO_MODE": value}):
        assert config.is_demo_mode()


def test_demo_never_looks_for_keys_or_a_database():
    """A fresh process with real-looking settings: demo mode must ignore them all."""
    script = (
        "from unittest.mock import patch\n"
        "stop = AssertionError('the demo must not call this')\n"
        "with patch('google.cloud.secretmanager.SecretManagerServiceClient', side_effect=stop), "
        "patch('firebase_admin.initialize_app', side_effect=stop), patch('google.genai.Client', side_effect=stop):\n"
        "    from dainandini.core import config; from dainandini.services import firestore_service, gemini_service\n"
        "print(config.DEMO_MODE, config.GEMINI_API_KEY, firestore_service.db, gemini_service.client)\n"
    )
    env = {**os.environ, "DEMO_MODE": "true", "GEMINI_API_KEY": "x", "GCP_PROJECT_ID": "x", "PYTHONPATH": str(ROOT)}
    done = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, cwd=ROOT)
    assert done.stdout.split() == ["True", "None", "None", "None"], done.stderr


def test_main_also_works_as_a_plain_script():
    with patch.object(config, "DEMO_MODE", True), patch.object(theme, "sync_browser"):
        at = AppTest.from_file(str(ROOT / "main.py"), default_timeout=30).run()
    assert not at.exception and demo.BANNER in text(at)


def test_why_it_is_a_demo_shows_once_per_visit_and_on_request(at):
    assert demo.WHY.strip() in text(at)
    assert at.button(key="view_demo_btn").label == "View demo"
    links = [link.proto.url for link in at.get("link_button")]
    assert links[0].startswith("https://drive.google.com/file/d/")
    assert links[1:] == ["https://github.com/RAKSHITH-0804/dainandini", "https://www.linkedin.com/in/rakshith-on"]
    at.button(key="nav_insights").click().run()
    assert demo.WHY.strip() not in text(at)
    at.button(key="about_demo_btn").click().run()
    assert demo.WHY.strip() in text(at)


def test_demo_person(at):
    assert "Rakshith?" in text(at) and at.button(key="account").label == "Rakshith"
