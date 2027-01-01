"""Crisis helplines are on screen without any help from Gemini."""
import re
from unittest.mock import patch

import pytest

from dainandini.services import gemini_service as gs, prompts
from dainandini.ui import helplines


LINE, BOX = 'class="dn-helplines"', 'class="dn-helplines-box"'


def shown(at) -> str:
    """The HTML on the page, without the style sheets."""
    return " ".join(h.proto.body for h in at.get("html") if "<style" not in h.proto.body)


def test_numbers_match_what_gemini_is_told():
    with patch.object(helplines.st, "html") as html:
        helplines.show_line()
        helplines.show_box()
    numbers = {n for call in html.call_args_list for n in re.findall(r'<a href="tel:\d+">([\d-]+)</a>', call.args[0])}
    assert numbers == {"14416", "1-800-891-4416", "988", "112"}
    assert all(n in prompts.CRISIS_RESOURCES for n in numbers)


def test_line_is_on_every_writing_screen(app):
    app.at.run()
    assert "tel:14416" in shown(app.at) and "tel:988" in shown(app.at)
    app.at.button(key="open_e1").click().run()
    assert LINE in shown(app.at)
    app.at.button(key="nav_perspective").click().run()
    assert LINE in shown(app.at) and BOX not in shown(app.at)


@pytest.mark.parametrize("error", [gs.AIServiceError("Busy."), RuntimeError("unexpected")])
def test_full_list_when_a_chat_reply_fails(app, error):
    app.chat.send_message.side_effect = error
    app.at.run()
    app.at.chat_input[0].set_value("I don't want to be here any more").run()
    assert app.at.button(key="chat_retry_btn")
    assert BOX in shown(app.at) and "1-800-891-4416" in shown(app.at)


def test_full_list_when_perspective_shift_fails(app):
    app.at.run()
    app.at.button(key="nav_perspective").click().run()
    app.at.text_area(key="shift_thought").set_value("I am a burden")
    with patch.object(gs, "suggest_perspective", side_effect=gs.AIServiceError("Busy.")):
        app.at.button(key="shift_btn").click().run()
    assert BOX in shown(app.at)
