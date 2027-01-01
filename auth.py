import os
import logging
import streamlit as st

from config import IS_PRODUCTION  # importing config also loads .env
from brand import APP_NAME, LANDSCAPE_FILE, logo_svg
from theme import current_theme, theme_colors, theme_dialog

logger = logging.getLogger(__name__)

SIGN_IN_ERROR_MESSAGE = "Sign-in isn't available right now. Please try again in a moment."

# Google sign-in uses Streamlit's built-in OpenID Connect login (st.login).
# It creates and checks the OAuth `state` and `nonce`, keeps them in a signed
# browser cookie so they survive the redirect, and verifies Google's ID token.
# Its settings live in the [auth] section of .streamlit/secrets.toml.

def is_dev_login_enabled() -> bool:
    """The sandbox login is for local development only, never on Cloud Run."""
    return os.environ.get("APP_ENV", "").strip().lower() == "development" and not IS_PRODUCTION

SIGN_IN_RESULT_MESSAGES = {
    "cancelled": "Sign-in didn't finish because it was cancelled. You can try again.",
    "failed": "Sign-in didn't finish. Please try again.",
}

def show_sign_in_result():
    """Explain a cancelled or failed Google sign-in (reported by main.py)."""
    if "signin" in st.query_params:
        st.session_state.signin_result = st.query_params["signin"]
        del st.query_params["signin"]  # so a refresh doesn't repeat it
    message = SIGN_IN_RESULT_MESSAGES.get(st.session_state.get("signin_result"))
    if message:
        st.warning(message)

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
        "picture": st.user.get("picture") or "",
    }
    st.session_state.authenticated = True
    return True

def first_name(user: dict) -> str:
    """The name to greet the user with, without a title such as "Dr"."""
    titles = {"dr", "mr", "mrs", "ms", "prof"}
    names = [part for part in user["name"].split() if part.lower().rstrip(".") not in titles]
    return names[0] if names else user["name"].strip() or "friend"

def set_authenticated_user(email: str, name: str = None, picture: str = None, user_id: str = None):
    """Create a local session without Google. Used only by the dev sandbox login."""
    clean_email = email.lower().strip()
    clean_name = name or clean_email.split("@")[0].capitalize()
    clean_id = user_id or f"goog_{clean_email.replace('@', '_').replace('.', '_')}"
    
    st.session_state.authenticated = True
    st.session_state.user = {
        "id": clean_id,
        "email": clean_email,
        "name": clean_name,
        "picture": picture or ""
    }

def logout_user():
    """Clear everything held for this user, including the sign-in cookie."""
    theme = current_theme()
    st.session_state.clear()
    st.session_state.theme = theme
    if st.user.get("is_logged_in", False):
        st.logout()  # deletes the cookie and reloads the page
        st.stop()
    st.rerun()

PRIVACY_TEXT = f"""
- Your messages, photos and voice notes are sent to Google's Gemini API to write replies and insights.
- Your conversations, moods, places and insights are saved in a Google Firestore database under your Google account ID. Photos and voice notes are not saved.
- Entries are not end-to-end encrypted. The people who run {APP_NAME} can technically read the database.
- You can delete one entry, or all of your data in Settings, at any time.

{APP_NAME} is for reflection only. It is not medical advice.
"""

@st.dialog("Privacy")
def privacy_dialog():
    st.markdown(PRIVACY_TEXT)

def show_login_page():
    """Login page: a cover on the left and sign-in on the right. Its styles are in theme.py."""
    with st.container(key="cover"):
        st.markdown(f"""
            <div class="dn-cover-brand">{logo_svg("#fae1b1", theme_colors()["petal"])}<span>{APP_NAME}</span></div>
        """, unsafe_allow_html=True)
        st.image(str(LANDSCAPE_FILE), width="stretch")
        st.markdown("""
            <div class="dn-cover-title">Every day<br><em>has a story.</em></div>
        """, unsafe_allow_html=True)

    if st.button(theme_colors()["name"], key="login_theme_btn", icon=":material/palette:", type="tertiary"):
        theme_dialog()

    with st.container(key="login_card"):
        st.markdown(f"""
            <div class="dn-login">
                <div class="dn-login-stamp">Your AI journal</div>
                <h1>Welcome to<br>{APP_NAME}</h1>
                <p>Start with a thought, a photo or a voice note. Talk through your day and save the conversation as a reflection.</p>
            </div>
        """, unsafe_allow_html=True)
        show_sign_in_result()
        if st.button("Continue with Google", key="google_signin_btn", width="stretch"):
            start_google_login()
        if is_dev_login_enabled() and st.button("Local developer login", key="dev_login_btn", width="stretch"):
            set_authenticated_user(email="developer@example.com", name="Developer Sandbox")
            st.rerun()
        st.caption(
            "Entries are saved in Firestore under your Google account ID and sent to Gemini to write replies. "
            "For reflection only, not medical advice."
        )

    if st.button("Privacy", key="privacy_btn", type="tertiary"):
        privacy_dialog()
