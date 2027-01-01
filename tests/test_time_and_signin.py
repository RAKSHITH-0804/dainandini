"""Time zones, streaks and the sign-in result message."""
import asyncio
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from dainandini.core import analytics, entries, time_utils
from dainandini.ui.screens import login
from main import SignInResultMiddleware

IST = ZoneInfo("Asia/Kolkata")
LATE_UTC = datetime(2026, 9, 5, 20, 0, tzinfo=timezone.utc)  # 01:30 on 6 Sep in India


@pytest.mark.parametrize("name, expected", [
    ("America/New_York", "America/New_York"), (None, "Asia/Kolkata"), ("Not/AZone", "Asia/Kolkata"),
    ("../../etc", "Asia/Kolkata"),
])
def test_user_timezone(name, expected):
    with patch.object(time_utils.st, "context", SimpleNamespace(timezone=name)):
        assert time_utils.user_timezone().key == expected


def test_to_local():
    assert time_utils.to_local(LATE_UTC, IST).day == 6
    assert time_utils.to_local(LATE_UTC.replace(tzinfo=None), IST).day == 6
    assert time_utils.to_local("2026-09-05T20:00:00Z", IST).day == 6
    assert time_utils.to_local("2026-09-05", IST).day == 5
    assert time_utils.to_local("nonsense", IST) is None and time_utils.to_local(None, IST) is None


def test_streaks():
    today = date(2026, 9, 6)
    days = {today - timedelta(days=d) for d in (0, 1, 4, 5, 6)}
    assert analytics.streaks(days, today) == (2, 3)
    assert analytics.streaks(days - {today}, today) == (1, 3)  # today isn't over yet
    assert analytics.streaks({today - timedelta(days=5)}, today) == (0, 1)
    assert analytics.streaks(set(), today) == (0, 0)


def test_entries_belong_to_the_local_or_chosen_day():
    assert entries.entry_day({"created_at": LATE_UTC}, IST) == date(2026, 9, 6)
    assert entries.entry_day({"created_at": LATE_UTC, "entry_date": "2026-08-01"}, IST) == date(2026, 8, 1)
    assert entries.entry_day({"created_at": LATE_UTC, "entry_date": None}, IST) == date(2026, 9, 6)
    assert entries.entry_day({}, IST) is None


def callback(query, cookie=None, path="/oauth2callback"):
    async def inner(scope, receive, send):
        headers = [(b"location", b"/")]
        if cookie:
            headers.append((b"set-cookie", cookie))
        await send({"type": "http.response.start", "status": 302, "headers": headers})

    sent = []

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "path": path, "query_string": query}
    asyncio.run(SignInResultMiddleware(inner)(scope, None, send))
    return dict(sent[0]["headers"])[b"location"]


def test_sign_in_results_are_reported():
    assert callback(b"error=access_denied&state=x") == b"/?signin=cancelled"
    assert callback(b"code=x&state=x") == b"/?signin=failed"
    assert callback(b"code=x", b'_streamlit_user=""; Max-Age=0') == b"/?signin=failed"
    assert callback(b"code=x", b"_streamlit_user=abc; Max-Age=2592000") == b"/"
    assert callback(b"error=access_denied", path="/other") == b"/"


@pytest.mark.parametrize("result", ["cancelled", "failed", "<script>"])
def test_login_page_explains_the_result(app, result):
    app.at.session_state["authenticated"] = False
    app.at.query_params["signin"] = result
    app.at.run()
    expected = [login.SIGN_IN_RESULT_MESSAGES[result]] if result in login.SIGN_IN_RESULT_MESSAGES else []
    assert [w.value for w in app.at.warning] == expected
    assert "signin" not in app.at.query_params
