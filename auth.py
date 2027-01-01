import os
import logging
import streamlit as st

from config import IS_PRODUCTION  # importing config also loads .env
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
    "cancelled": "Sign-in was cancelled. You can try again whenever you're ready.",
    "failed": "We couldn't sign you in with Google. Please try again.",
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

GOOGLE_LOGO = """<svg viewBox="0 0 24 24" aria-hidden="true">
<path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
<path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
<path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/>
<path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/>
</svg>"""

def show_login_page():
    """Login page. Its styles are in theme.py."""
    st.markdown("""
        <div class="dn-login">
            <div class="dn-login-brand">Dainandini</div>
            <div class="dn-login-title">Turn scattered thoughts into clarity with <span>Gemini</span></div>
            <div class="dn-muted">Journal by text, voice or photo, and get gentle questions and a clearer view of your days.</div>
        </div>
    """, unsafe_allow_html=True)

    if st.button(theme_colors()["name"], key="login_theme_btn", icon=":material/palette:"):
        theme_dialog()

    with st.container(key="login_card"):
        st.markdown(f"""
            <div class="dn-login-card">{GOOGLE_LOGO}
                <div>Continue with your Google account</div>
                <div class="dn-muted">Dainandini never sees your password.</div>
            </div>
        """, unsafe_allow_html=True)
        show_sign_in_result()
        if st.button("Sign in with Google", key="google_signin_btn", width="stretch", type="primary"):
            start_google_login()
        if is_dev_login_enabled() and st.button("🧪 Local Dev Sandbox Login", width="stretch"):
            set_authenticated_user(email="developer@example.com", name="Developer Sandbox")
            st.rerun()

    st.markdown("""
        <div class="dn-features">
            <div class="dn-feature">🛡️<b>Your own journal space</b>
                <div class="dn-muted">Entries are saved under your Google account ID, and the app only loads them after you sign in. They are sent to Gemini to write replies and insights.</div>
            </div>
            <div class="dn-feature">💬<b>Speak, type, or show</b>
                <div class="dn-muted">Add voice notes and photos to your writing. Gemini considers them together.</div>
            </div>
            <div class="dn-feature">📈<b>See your patterns</b>
                <div class="dn-muted">Follow your mood, themes and streaks, and get a weekly digest.</div>
            </div>
        </div>
    """, unsafe_allow_html=True)
