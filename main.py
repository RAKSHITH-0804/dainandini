"""Server entry point: `streamlit run main.py`.

Runs dainandini/app.py and adds one thing Streamlit's built-in login lacks: when Google
sign-in is cancelled or fails, the login page is told, so it can say so.
"""
import runpy
from pathlib import Path
from urllib.parse import parse_qs

import streamlit as st
from starlette.datastructures import MutableHeaders
from starlette.middleware import Middleware
from streamlit.runtime.scriptrunner import get_script_run_ctx

CALLBACK_PATH = "/oauth2callback"
USER_COOKIE = "_streamlit_user"


def _signed_in(headers: MutableHeaders) -> bool:
    """True if the response stores a sign-in cookie (and doesn't just clear one)."""
    return any(
        cookie.startswith(USER_COOKIE) and "max-age=0" not in cookie.lower()
        for cookie in headers.getlist("set-cookie")
    )


class SignInResultMiddleware:
    """Send failed sign-ins to `/?signin=cancelled` or `/?signin=failed`."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].endswith(CALLBACK_PATH):
            await self.app(scope, receive, send)
            return

        error = parse_qs(scope["query_string"].decode("latin-1")).get("error", [""])[0]
        result = "cancelled" if error == "access_denied" else "failed"

        async def send_with_result(message):
            if message["type"] == "http.response.start" and 300 <= message["status"] < 400:
                headers = MutableHeaders(scope=message)
                if not _signed_in(headers):
                    headers["location"] = f"{headers.get('location', '/')}?signin={result}"
            await send(message)

        await self.app(scope, receive, send_with_result)


app = st.App("dainandini/app.py", middleware=[Middleware(SignInResultMiddleware)])

if get_script_run_ctx():
    # The host ran this file as a plain script instead of as a server. The page still
    # works; only the message about cancelled sign-ins is missing.
    runpy.run_path(str(Path(__file__).parent / "dainandini" / "app.py"), run_name="__main__")
