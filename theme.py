"""Theme names, colours and all of the app's CSS.

`apply_theme()` is called once per run, at the top of app.py. To change a colour,
edit THEMES; the CSS below only uses the variables defined there.
"""
import streamlit as st

WARM_CHARCOAL = "🍂 Warm Charcoal"
OBSIDIAN_FLAME = "🔥 Obsidian Flame"
DEFAULT_THEME = WARM_CHARCOAL

# Keep Warm Charcoal in step with .streamlit/config.toml, which colours the parts
# of Streamlit that are drawn before this CSS loads.
THEMES = {
    WARM_CHARCOAL: {
        "page": "linear-gradient(135deg, #1C1917 0%, #241F1B 100%)",
        "sidebar": "#181513",
        "surface": "#24201D",
        "surface-raised": "#2A2420",
        "surface-high": "#38302A",
        "border": "#443A2E",
        "primary": "#E8B25C",
        "primary-gradient": "linear-gradient(135deg, #C9852F 0%, #E8B25C 100%)",
        "on-primary": "#1C1917",
        "text": "#EAE3D8",
        "text-muted": "#B0A695",
        "font-heading": "'Roboto', sans-serif",
        "font-body": "'Roboto', sans-serif",
        "chart-marker": "#C9852F",
    },
    OBSIDIAN_FLAME: {
        "page": "#050404",
        "sidebar": "#0C0C0E",
        "surface": "#0C0C0E",
        "surface-raised": "#151518",
        "surface-high": "#1E1E22",
        "border": "#3A2A24",
        "primary": "#FF6A2B",
        "primary-gradient": "linear-gradient(135deg, #FF4C00 0%, #FF7A33 100%)",
        "on-primary": "#140600",
        "text": "#F5F5F7",
        "text-muted": "#A1A1AA",
        "font-heading": "'Playfair Display', Georgia, serif",
        "font-body": "'Inter', sans-serif",
        "chart-marker": "#FF7A33",
    },
}
THEME_NAMES = list(THEMES)


def current_theme() -> str:
    """The chosen theme, or the default when nothing valid is chosen."""
    if st.session_state.get("theme") not in THEMES:
        st.session_state.theme = DEFAULT_THEME
    return st.session_state.theme


def theme_picker():
    """Theme dropdown. The choice applies from the top of the next run."""
    def save_choice():
        st.session_state.theme = st.session_state.theme_picker

    st.selectbox(
        "Theme", THEME_NAMES, index=THEME_NAMES.index(current_theme()),
        key="theme_picker", on_change=save_choice, label_visibility="collapsed",
    )


def apply_theme(login_page: bool = False):
    """Inject the CSS for the current theme."""
    variables = "\n".join(
        f"--rp-{name}: {value};"
        for name, value in THEMES[current_theme()].items()
        if not name.startswith("chart-")
    )
    page_css = LOGIN_CSS if login_page else ""
    st.html(f"<style>{FONTS}\n:root {{\n{variables}\n}}\n{BASE_CSS}\n{page_css}</style>")


FONTS = (
    "@import url('https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700"
    "&family=Inter:wght@400;500;600&family=Playfair+Display:wght@600;700&display=swap');"
)

BASE_CSS = """
/* ---------- Page ---------- */
.stApp { background: var(--rp-page); color: var(--rp-text); font-family: var(--rp-font-body); }
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5 {
    font-family: var(--rp-font-heading); color: var(--rp-text);
}
.stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button p { font-family: var(--rp-font-body); }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--rp-text-muted); opacity: 1; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] { padding: 2.75rem 2rem 1.5rem; }
[data-testid="stSidebar"] { background: var(--rp-sidebar); border-right: 1px solid var(--rp-border); }

/* Streamlit pulls the next element up after Markdown; our own blocks don't need that */
[data-testid="stMarkdownContainer"]:has(> [class^="rp-"]) { margin-bottom: 0; }

/* ---------- Buttons ---------- */
body [data-testid="stBaseButton-secondary"],
[data-testid="stPopoverButton"] {
    background: var(--rp-surface-raised); color: var(--rp-text); border: 1px solid var(--rp-border);
}
body [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stPopoverButton"]:hover {
    background: var(--rp-surface-high); color: var(--rp-primary); border-color: var(--rp-primary);
}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-secondaryFormSubmit"] {
    background: var(--rp-primary-gradient); color: var(--rp-on-primary); border: none;
}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover {
    color: var(--rp-on-primary); filter: brightness(1.08);
}
.stApp button:focus-visible { outline: 2px solid var(--rp-primary); outline-offset: 2px; }

/* ---------- Inputs ---------- */
[data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
[data-testid="stSelectbox"] [role="group"], [data-testid="stFileUploaderDropzone"] {
    background: var(--rp-surface-raised); border-color: var(--rp-border); color: var(--rp-text);
}
[data-testid="stSelectbox"] input { color: var(--rp-text); }
[data-testid="stTextInputRootElement"] *, [data-testid="stTextAreaRootElement"] * { background: transparent; color: var(--rp-text); }
.stApp input::placeholder, .stApp textarea::placeholder { color: var(--rp-text-muted); opacity: 1; }
[data-testid="stSelectbox"] [role="group"]:focus-within, [data-testid="stTextInputRootElement"]:focus-within, [data-testid="stTextAreaRootElement"]:focus-within {
    border-color: var(--rp-primary);
}
[data-testid="stChatInput"] > div { background: var(--rp-surface-raised); border: 1px solid var(--rp-border); }
[data-testid="stChatInput"] > div:focus-within { border-color: var(--rp-primary); }
[data-testid="stChatInput"] textarea { color: var(--rp-text); caret-color: var(--rp-primary); }
[data-testid="stChatInputSubmitButton"]:not(:disabled) { background: var(--rp-primary); color: var(--rp-on-primary); }

/* ---------- Dropdowns, popovers and dialogs ----------
   These are attached to the page body, outside .stApp, so they need their own rules. */
[data-testid="stPopoverBody"], [data-testid="stDialog"] [role="dialog"] {
    background: var(--rp-surface); color: var(--rp-text); border: 1px solid var(--rp-border);
    font-family: var(--rp-font-body);
}
[data-testid="stSelectboxVirtualDropdown"] { background: var(--rp-surface-raised); }
[role="listbox"] [role="option"] { background: transparent; color: var(--rp-text); }
[role="listbox"] [role="option"]:hover, [role="listbox"] [role="option"][aria-selected="true"] {
    background: var(--rp-surface-high); color: var(--rp-primary);
}

/* ---------- Tabs, expanders, forms ---------- */
[data-testid="stTab"] p { color: var(--rp-text-muted); }
[data-testid="stTab"]:hover p, [data-testid="stTab"][aria-selected="true"] p { color: var(--rp-primary); }
[data-testid="stTab"] .react-aria-SelectionIndicator { background: var(--rp-primary); }
[data-testid="stExpander"] details { background: var(--rp-surface-raised); border-color: var(--rp-border); }
[data-testid="stExpander"] summary:hover { color: var(--rp-primary); }
[data-testid="stForm"] { border-color: var(--rp-border); padding: 0.75rem; }

/* ---------- Top bar ---------- */
.rp-topbar {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 12px;
    background: var(--rp-surface); border: 1px solid var(--rp-border); border-radius: 12px; padding: 6px 12px;
}
.rp-brand { font-family: var(--rp-font-heading); font-size: 1.1rem; font-weight: 700; }
.rp-pills { display: flex; flex-wrap: wrap; gap: 6px; }
.rp-pill {
    background: var(--rp-surface-raised); border: 1px solid var(--rp-border); border-radius: 999px;
    color: var(--rp-text-muted); font-size: 0.75rem; padding: 2px 10px;
}
.rp-pill b { color: var(--rp-primary); }

/* ---------- Journal ---------- */
.rp-greeting { font-family: var(--rp-font-heading); font-size: 1.35rem; font-weight: 700; line-height: 1.3; }
.rp-muted { color: var(--rp-text-muted); font-size: 0.85rem; line-height: 1.5; }
.st-key-chat_scroll { height: clamp(260px, calc(100dvh - 27rem), 640px) !important; }
[data-testid="stChatMessage"] {
    background: var(--rp-surface); border: 1px solid var(--rp-border); border-radius: 4px 18px 18px 18px;
    color: var(--rp-text); max-width: 85%; padding: 0.75rem 1rem;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    flex-direction: row-reverse; margin-left: auto; background: var(--rp-surface-high);
    border-color: var(--rp-primary); border-radius: 18px 4px 18px 18px;
}
[data-testid="stChatMessageAvatarUser"], [data-testid="stChatMessageAvatarAssistant"] {
    background: var(--rp-primary); color: var(--rp-on-primary);
}

/* Rows that must stay side by side on a phone */
.st-key-composer [data-testid="stHorizontalBlock"], .st-key-history [data-testid="stHorizontalBlock"] {
    flex-wrap: nowrap; gap: 0.5rem;
}
.st-key-composer [data-testid="stColumn"], .st-key-history [data-testid="stColumn"] { min-width: 0; }
.st-key-composer [data-testid="stColumn"]:first-child { flex: 0 0 4rem; }
.st-key-composer [data-testid="stColumn"]:last-child { flex: 1 1 0; }
.st-key-history [data-testid="stColumn"]:first-child { flex: 1 1 0; }
.st-key-history [data-testid="stColumn"]:last-child { flex: 0 0 3rem; }
.st-key-history [data-testid="stColumn"]:first-child button,
.st-key-history [data-testid="stColumn"]:first-child button > div { justify-content: flex-start; }
.st-key-history [data-testid="stColumn"]:first-child button p { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* ---------- Sidebar ---------- */
.rp-section { color: var(--rp-text-muted); font-size: 0.72rem; font-weight: 600; letter-spacing: 0.08em; }
.rp-profile {
    display: flex; align-items: center; gap: 10px; background: var(--rp-surface);
    border: 1px solid var(--rp-border); border-radius: 16px; padding: 10px 12px;
}
.rp-profile > div:last-child { min-width: 0; }
.rp-profile-name, .rp-profile-email { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rp-profile-name { font-size: 0.88rem; font-weight: 600; }
.rp-profile-email { color: var(--rp-text-muted); font-size: 0.75rem; }
.rp-avatar {
    display: flex; flex: none; align-items: center; justify-content: center; width: 36px; height: 36px;
    border: 1.5px solid var(--rp-primary); border-radius: 999px; object-fit: cover;
    color: var(--rp-primary); font-weight: 600;
}
.rp-perspective {
    background: var(--rp-surface-high); border-left: 3px solid var(--rp-primary); border-radius: 12px;
    font-size: 0.85rem; line-height: 1.5; padding: 10px 14px;
}
.rp-perspective b { color: var(--rp-primary); }

/* ---------- Insights ---------- */
.rp-metrics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.rp-metric {
    background: var(--rp-surface); border: 1px solid var(--rp-border); border-radius: 16px;
    padding: 14px 10px; text-align: center;
}
.rp-metric span { color: var(--rp-text-muted); font-size: 0.78rem; }
.rp-metric strong { display: block; font-family: var(--rp-font-heading); font-size: 1.7rem; line-height: 1.3; }
.st-key-digest_paper { background: var(--rp-surface); border: 1px solid var(--rp-border); border-radius: 18px; padding: 24px; }
.rp-footer { border-top: 1px solid var(--rp-border); margin-top: 16px; padding-top: 10px; text-align: center; }

/* ---------- Connection problem page ---------- */
.rp-splash { padding-top: 30vh; text-align: center; }

@media (max-width: 640px) {
    [data-testid="stMainBlockContainer"] { padding: 3.25rem 0.9rem 1rem; }
    .rp-metrics { grid-template-columns: repeat(2, 1fr); }
    .st-key-chat_scroll { height: clamp(240px, 42dvh, 420px) !important; }
    [data-testid="stChatMessage"] { max-width: 95%; }
    .st-key-digest_paper { padding: 16px; }
}
"""

LOGIN_CSS = """
[data-testid="stHeader"] { display: none; }
[data-testid="stMainBlockContainer"] { max-width: 960px; padding: 1.5rem 1.25rem; }
.rp-login { margin: 0 auto; max-width: 640px; text-align: center; }
.rp-login-brand { font-family: var(--rp-font-heading); font-size: 2rem; font-weight: 700; }
.rp-login-title { font-family: var(--rp-font-heading); font-size: 1.75rem; font-weight: 700; line-height: 1.2; margin: 14px 0 8px; }
.rp-login-title span { color: var(--rp-primary); }
.st-key-login_card {
    background: var(--rp-surface); border: 1px solid var(--rp-border); border-radius: 16px;
    margin: 0 auto; max-width: 400px; padding: 18px 20px;
}
.rp-login-card { text-align: center; }
.rp-login-card svg { height: 24px; width: 24px; }
.rp-login-card div:first-of-type { font-weight: 600; }
.rp-features { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.rp-feature { background: var(--rp-surface); border: 1px solid var(--rp-border); border-radius: 12px; padding: 14px; }
.rp-feature b { display: block; margin: 4px 0; }
@media (max-width: 760px) {
    .rp-features { grid-template-columns: 1fr; }
    .rp-login-title { font-size: 1.4rem; }
}
"""
