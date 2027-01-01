"""Google sign-in and the signed-in user. The login page is ui/screens/login.py."""
import os
import logging
import streamlit as st

from dainandini.core.config import IS_PRODUCTION  # importing config also loads .env

logger = logging.getLogger(__name__)

SIGN_IN_ERROR_MESSAGE = "Sign-in isn't available right now. Please try again in a moment."

# Google sign-in uses Streamlit's built-in OpenID Connect login (st.login).
# It creates and checks the OAuth `state` and `nonce`, keeps them in a signed
# browser cookie so they survive the redirect, and verifies Google's ID token.
# Its settings live in the [auth] section of .streamlit/secrets.toml.


def is_dev_login_enabled() -> bool:
    """The sandbox login is for local development only, never on Cloud Run."""
    return os.environ.get("APP_ENV", "").strip().lower() == "development" and not IS_PRODUCTION


def start_google_login():
    """Send the browser to Google. Setup problems are logged, not shown."""
    try:
        st.login()
    except Exception:
        logger.exception("Could not start Google sign-in. Check [auth] in .streamlit/secrets.toml.")
        st.error(SIGN_IN_ERROR_MESSAGE)


def sync_google_user() -> bool:
    """Copy the verified Google identity into session state. True if signed in."""
    if not st.user.get("is_logged_in", False):
        return False

    # `sub` is Google's permanent user ID and the key of the user's Firestore path.
    sub = str(st.user.get("sub") or "").strip()
    if not sub:
        logger.error("Google sign-in returned no 'sub' claim; refusing the session.")
        st.error(SIGN_IN_ERROR_MESSAGE)
        return False

    email = str(st.user.get("email") or "").strip().lower()
    st.session_state.user = {
        "id": sub,
        "email": email,
        "name": st.user.get("name") or email.split("@")[0].capitalize() or "Google User",
    }
    st.session_state.authenticated = True
    return True


def first_name(user: dict) -> str:
    """The name to greet the user with, without a title such as "Dr"."""
    titles = {"dr", "mr", "mrs", "ms", "prof"}
    names = [part for part in user["name"].split() if part.lower().rstrip(".") not in titles]
    return names[0] if names else user["name"].strip() or "friend"


def set_authenticated_user(email: str, name: str):
    """Create a local session without Google. Used only by the dev sandbox login."""
    st.session_state.authenticated = True
    st.session_state.user = {
        "id": f"goog_{email.replace('@', '_').replace('.', '_')}",
        "email": email,
        "name": name,
    }
