"""Theme names, colours and all of the app's CSS.

`apply_theme()` is called once per run, at the top of app.py. To change a colour,
edit THEMES; the CSS below only uses the variables defined there.
"""
import streamlit as st

from brand import data_uri, image_uri, logo_svg

DEFAULT_THEME = "ink"
THEME_COOKIE = "dainandini_theme"

# Keep Ink & Ivory in step with .streamlit/config.toml, which colours the parts
# of Streamlit that are drawn before this CSS loads.
THEMES = {
    "ink": {
        "name": "Ink & Ivory", "dark": False,
        "page": "#faf6ec", "sidebar": "#203652", "surface": "#fffdf7", "surface-raised": "#fffdf7",
        "surface-high": "#e2e9ee", "border": "#ded8ca", "primary": "#304f78", "primary-text": "#304f78",
        "on-primary": "#ffffff", "text": "#233857", "text-muted": "#5f656f", "gold": "#cb9657",
        "petal": "#d6ad75", "danger": "#b23f31",
    },
    "rose": {
        "name": "Rosewood", "dark": False,
        "page": "#fcf4f0", "sidebar": "#532f43", "surface": "#fffcfa", "surface-raised": "#fffcfa",
        "surface-high": "#f1dfe3", "border": "#e8d7d4", "primary": "#854861", "primary-text": "#854861",
        "on-primary": "#ffffff", "text": "#552d40", "text-muted": "#715d67", "gold": "#bd795f",
        "petal": "#eab092", "danger": "#b0392d",
    },
    "forest": {
        "name": "Forest", "dark": False,
        "page": "#fbfaf6", "sidebar": "#173e34", "surface": "#ffffff", "surface-raised": "#ffffff",
        "surface-high": "#e7efe6", "border": "#e1e2da", "primary": "#235c48", "primary-text": "#235c48",
        "on-primary": "#ffffff", "text": "#223d33", "text-muted": "#5f6a63", "gold": "#be9158",
        "petal": "#94bc95", "danger": "#b23f31",
    },
    "night": {
        "name": "Midnight", "dark": True,
        "page": "#1c1e2a", "sidebar": "#141520", "surface": "#292c3b", "surface-raised": "#292c3b",
        "surface-high": "#38344d", "border": "#403f50", "primary": "#79619b", "primary-text": "#c9b3ee",
        "on-primary": "#ffffff", "text": "#f5ebdd", "text-muted": "#c6becc", "gold": "#edba7d",
        "petal": "#b89ee3", "danger": "#ff9d8f",
    },
    "charcoal": {
        "name": "Warm Charcoal", "dark": True,
        "page": "#1f1b18", "sidebar": "#181513", "surface": "#2a2420", "surface-raised": "#2a2420",
        "surface-high": "#38302a", "border": "#443a2e", "primary": "#e8b25c", "primary-text": "#e8b25c",
        "on-primary": "#1c1917", "text": "#eae3d8", "text-muted": "#b0a695", "gold": "#c9852f",
        "petal": "#e8b25c", "danger": "#ff9d8f",
    },
    "obsidian": {
        "name": "Obsidian Flame", "dark": True,
        "page": "#050404", "sidebar": "#0c0c0e", "surface": "#151518", "surface-raised": "#151518",
        "surface-high": "#1e1e22", "border": "#3a2a24", "primary": "#ff6a2b", "primary-text": "#ff7a33",
        "on-primary": "#140600", "text": "#f5f5f7", "text-muted": "#a1a1aa", "gold": "#ff7a33",
        "petal": "#ff7a33", "danger": "#ff9d8f",
    },
}
SIDEBAR_TEXT = "#fff8ec"

_save_cookie = st.components.v2.component(
    "dainandini_theme_cookie",
    js="""
export default function ({ data }) {
    const secure = location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `${data.name}=${data.value}; path=/; max-age=31536000; SameSite=Lax${secure}`;
}
""",
)


def current_theme() -> str:
    """The chosen theme: this session's, else the one remembered by the browser, else the default."""
    if st.session_state.get("theme") not in THEMES:
        remembered = st.context.cookies.get(THEME_COOKIE)
        st.session_state.theme = remembered if remembered in THEMES else DEFAULT_THEME
    return st.session_state.theme


def theme_colors() -> dict:
    return THEMES[current_theme()]


def remember_theme():
    """Keep the choice in a cookie, so it survives a reload and works before sign-in."""
    with st.container(key="theme_cookie"):
        _save_cookie(data={"name": THEME_COOKIE, "value": current_theme()}, key="theme_cookie_writer")


def theme_logo(on_sidebar: bool = False) -> str:
    """The lotus in the current theme's colours."""
    colors = theme_colors()
    if on_sidebar:
        return logo_svg("#fff3d9", colors["petal"])
    return logo_svg("#e4d4ef" if current_theme() == "night" else colors["primary"],
                    colors["petal"] if colors["petal"] != colors["primary"] else colors["text-muted"])


@st.dialog("Journal theme")
def theme_dialog():
    """Six swatches. The choice applies from the top of the next run."""
    with st.container(key="theme_grid"):
        slugs = list(THEMES)
        for row in range(0, len(slugs), 2):
            for column, slug in zip(st.columns(2), slugs[row:row + 2]):
                chosen = slug == current_theme()
                if column.button(THEMES[slug]["name"], key=f"theme_{slug}", width="stretch",
                                 type="primary" if chosen else "secondary"):
                    st.session_state.theme = slug
                    st.rerun()
    st.caption("Your choice is remembered in this browser.")


def _swatch_css() -> str:
    """Small previews drawn above each theme's name."""
    rules = []
    for slug, c in THEMES.items():
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 210 72" preserveAspectRatio="none">'
               f'<rect width="210" height="72" fill="{c["page"]}"/><rect width="50" height="72" fill="{c["sidebar"]}"/>'
               f'<rect x="109" y="17" width="36" height="3" rx="1.5" fill="{c["primary"]}"/>'
               f'<rect x="71" y="29" width="118" height="20" rx="6" fill="{c["surface"]}" stroke="{c["border"]}"/></svg>')
        rules.append(f'.st-key-theme_{slug} button::before {{ background-image: url("{data_uri(svg)}"); }}')
    return "\n".join(rules)


def apply_theme(login_page: bool = False):
    """Inject the CSS for the current theme."""
    colors = theme_colors()
    variables = "\n".join(f"--dn-{name}: {value};" for name, value in colors.items() if name not in ("name", "dark"))
    scheme = "dark" if colors["dark"] else "light"
    page_css = LOGIN_CSS + _google_button_css() if login_page else ""
    st.html(f"<style>:root {{\ncolor-scheme: {scheme};\n{variables}\n}}\n{BASE_CSS}\n{_swatch_css()}\n{page_css}</style>")


BASE_CSS = """
/* ---------- Page ---------- */
.stApp { background: var(--dn-page); color: var(--dn-text); font-family: 'Segoe UI', system-ui, Roboto, Arial, sans-serif; }
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5 {
    font-family: Georgia, 'Noto Serif', serif; color: var(--dn-text);
}
.stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button p { font-family: 'Segoe UI', system-ui, Roboto, Arial, sans-serif; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--dn-text-muted); opacity: 1; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] { padding: 2.75rem 2rem 1.5rem; }
[data-testid="stSidebar"] { background: var(--dn-sidebar); border-right: 1px solid var(--dn-border); }

/* Streamlit pulls the next element up after Markdown; our own blocks don't need that */
[data-testid="stMarkdownContainer"]:has(> [class^="dn-"]) { margin-bottom: 0; }

/* Streamlit's own text colour comes from the light base theme, so let ours through everywhere */
body [data-testid="stElementContainer"], body [data-testid="stLayoutWrapper"], body [data-testid="stVerticalBlock"],
body [data-testid="stMarkdownContainer"], body [data-testid="stMarkdownContainer"] :is(p, li, ul, ol, h1, h2, h3, h4, strong, em),
body [data-testid="stDialog"] [role="dialog"] *, body [data-testid="stChatMessage"], body [data-testid="stWidgetLabel"],
body [data-testid="stText"], body [data-testid="stExpander"] summary { color: inherit; }
body [data-testid="stMain"], body [data-testid="stBottom"], body [data-testid="stDialog"] { color: var(--dn-text); }
body [data-testid="stDialog"] { background: #101f1a66; }

/* Messages such as "Sign-in didn't finish" */
body [data-testid="stAlertContainer"] {
    background: var(--dn-surface-high); border: 1px solid var(--dn-gold); color: var(--dn-text); border-radius: 12px;
}
body [data-testid="stAlertContainer"] * { color: var(--dn-text); }

/* ---------- Buttons ---------- */
body [data-testid="stBaseButton-secondary"],
[data-testid="stPopoverButton"] {
    background: var(--dn-surface-raised); color: var(--dn-text); border: 1px solid var(--dn-border);
}
body [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stPopoverButton"]:hover {
    background: var(--dn-surface-high); color: var(--dn-primary-text); border-color: var(--dn-primary);
}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-secondaryFormSubmit"] {
    background: var(--dn-primary); color: var(--dn-on-primary); border: none;
}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover {
    color: var(--dn-on-primary); filter: brightness(1.08);
}
.stApp button:focus-visible { outline: 2px solid var(--dn-primary); outline-offset: 2px; }

/* ---------- Inputs ---------- */
[data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
[data-testid="stSelectbox"] [role="group"], [data-testid="stFileUploaderDropzone"] {
    background: var(--dn-surface-raised); border-color: var(--dn-border); color: var(--dn-text);
}
[data-testid="stSelectbox"] input { color: var(--dn-text); }
[data-testid="stTextInputRootElement"] *, [data-testid="stTextAreaRootElement"] * { background: transparent; color: var(--dn-text); }
.stApp input::placeholder, .stApp textarea::placeholder { color: var(--dn-text-muted); opacity: 1; }
[data-testid="stSelectbox"] [role="group"]:focus-within, [data-testid="stTextInputRootElement"]:focus-within, [data-testid="stTextAreaRootElement"]:focus-within {
    border-color: var(--dn-primary);
}
[data-testid="stChatInput"] > div { background: var(--dn-surface-raised); border: 1px solid var(--dn-border); }
[data-testid="stChatInput"] > div:focus-within { border-color: var(--dn-primary); }
[data-testid="stChatInput"] textarea { color: var(--dn-text); caret-color: var(--dn-primary); }
[data-testid="stChatInputSubmitButton"]:not(:disabled) { background: var(--dn-primary); color: var(--dn-on-primary); }

/* ---------- Dropdowns, popovers and dialogs ----------
   These are attached to the page body, outside .stApp, so they need their own rules. */
[data-testid="stPopoverBody"], [data-testid="stDialog"] [role="dialog"] {
    background: var(--dn-surface); color: var(--dn-text); border: 1px solid var(--dn-border);
    font-family: 'Segoe UI', system-ui, Roboto, Arial, sans-serif;
}
[data-testid="stSelectboxVirtualDropdown"] { background: var(--dn-surface-raised); }
[role="listbox"] [role="option"] { background: transparent; color: var(--dn-text); }
[role="listbox"] [role="option"]:hover, [role="listbox"] [role="option"][aria-selected="true"] {
    background: var(--dn-surface-high); color: var(--dn-primary-text);
}

/* ---------- Theme picker ---------- */
[data-testid="stLayoutWrapper"]:has(> .st-key-theme_cookie) { display: none; }
.st-key-theme_grid button { flex-direction: column; gap: 8px; height: auto; padding: 9px; background: none; color: var(--dn-text); border: 1px solid var(--dn-border); }
.st-key-theme_grid button[data-testid="stBaseButton-primary"] { background: var(--dn-surface-high); outline: 2px solid var(--dn-primary-text); }
.st-key-theme_grid button::before {
    content: ""; display: block; width: 100%; height: 72px; border-radius: 7px;
    background-size: 100% 100%; border: 1px solid #8883;
}

/* ---------- Tabs, expanders, forms ---------- */
[data-testid="stTab"] p { color: var(--dn-text-muted); }
[data-testid="stTab"]:hover p, [data-testid="stTab"][aria-selected="true"] p { color: var(--dn-primary-text); }
[data-testid="stTab"] .react-aria-SelectionIndicator { background: var(--dn-primary); }
[data-testid="stExpander"] details { background: var(--dn-surface-raised); border-color: var(--dn-border); }
[data-testid="stExpander"] summary:hover { color: var(--dn-primary-text); }
[data-testid="stForm"] { border-color: var(--dn-border); padding: 0.75rem; }

/* ---------- Top bar ---------- */
.dn-topbar {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 12px;
    background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 12px; padding: 6px 12px;
}
.dn-brand { font-family: Georgia, 'Noto Serif', serif; font-size: 1.1rem; font-weight: 700; }
.dn-pills { display: flex; flex-wrap: wrap; gap: 6px; }
.dn-pill {
    background: var(--dn-surface-raised); border: 1px solid var(--dn-border); border-radius: 999px;
    color: var(--dn-text-muted); font-size: 0.75rem; padding: 2px 10px;
}
.dn-pill b { color: var(--dn-primary-text); }

/* ---------- Journal ---------- */
.dn-greeting { font-family: Georgia, 'Noto Serif', serif; font-size: 1.35rem; font-weight: 700; line-height: 1.3; }
.dn-muted { color: var(--dn-text-muted); font-size: 0.85rem; line-height: 1.5; }
.st-key-chat_scroll { height: clamp(260px, calc(100dvh - 27rem), 640px) !important; }
[data-testid="stChatMessage"] {
    background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 4px 18px 18px 18px;
    color: var(--dn-text); max-width: 85%; padding: 0.75rem 1rem;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    flex-direction: row-reverse; margin-left: auto; background: var(--dn-surface-high);
    border-color: var(--dn-primary); border-radius: 18px 4px 18px 18px;
}
[data-testid="stChatMessageAvatarUser"], [data-testid="stChatMessageAvatarAssistant"] {
    background: var(--dn-primary); color: var(--dn-on-primary);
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
.dn-section { color: #fff8ecb8; font-size: 0.72rem; font-weight: 600; letter-spacing: 0.08em; }
.dn-profile {
    display: flex; align-items: center; gap: 10px; background: var(--dn-surface);
    border: 1px solid var(--dn-border); border-radius: 16px; padding: 10px 12px;
}
.dn-profile > div:last-child { min-width: 0; }
.dn-profile-name, .dn-profile-email { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dn-profile-name { font-size: 0.88rem; font-weight: 600; }
.dn-profile-email { color: var(--dn-text-muted); font-size: 0.75rem; }
.dn-avatar {
    display: flex; flex: none; align-items: center; justify-content: center; width: 36px; height: 36px;
    border: 1.5px solid var(--dn-primary); border-radius: 999px; object-fit: cover;
    color: var(--dn-primary-text); font-weight: 600;
}
.dn-perspective {
    background: var(--dn-surface-high); border-left: 3px solid var(--dn-primary); border-radius: 12px;
    font-size: 0.85rem; line-height: 1.5; padding: 10px 14px;
}
.dn-perspective b { color: var(--dn-primary-text); }

/* ---------- Insights ---------- */
.dn-metrics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.dn-metric {
    background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 16px;
    padding: 14px 10px; text-align: center;
}
.dn-metric span { color: var(--dn-text-muted); font-size: 0.78rem; }
.dn-metric strong { display: block; font-family: Georgia, 'Noto Serif', serif; font-size: 1.7rem; line-height: 1.3; }
.st-key-digest_paper { background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 18px; padding: 24px; }
.dn-footer { border-top: 1px solid var(--dn-border); margin-top: 16px; padding-top: 10px; text-align: center; }

/* ---------- Connection problem page ---------- */
.dn-splash { padding-top: 30vh; text-align: center; }

@media (max-width: 640px) {
    [data-testid="stMainBlockContainer"] { padding: 3.25rem 0.9rem 1rem; }
    .dn-metrics { grid-template-columns: repeat(2, 1fr); }
    .st-key-chat_scroll { height: clamp(240px, 42dvh, 420px) !important; }
    [data-testid="stChatMessage"] { max-width: 95%; }
    .st-key-digest_paper { padding: 16px; }
}
"""

LOGIN_CSS = """
[data-testid="stHeader"], [data-testid="stSidebar"] { display: none; }
body [data-testid="stMainBlockContainer"] {
    display: flex; flex-direction: column; min-height: 100dvh; max-width: none; margin-left: 47%; width: 53%; padding: 25px 36px;
}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] { flex: 1; }
body .st-key-login_theme_btn { align-self: flex-end; width: auto; }
[data-testid="stLayoutWrapper"]:has(> .st-key-login_card) { flex: 1; justify-content: center; }
body .st-key-login_card { max-width: 398px; margin: 0 auto; width: 100%; }
body .st-key-privacy_btn { align-self: center; width: auto; }
.st-key-privacy_btn button p { color: var(--dn-text-muted); text-decoration: underline; text-underline-offset: 4px; }

/* Cover */
.st-key-cover {
    position: fixed; inset: 0 53% 0 0; width: 47%; z-index: 2; background: var(--dn-sidebar); color: #fff6e2;
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: clamp(22px, 4vh, 55px);
}
.st-key-cover::before {
    content: ""; position: absolute; inset: 23px; border: 1px solid #ebcf904f; outline: 1px solid #ebcf9030;
    outline-offset: 5px; pointer-events: none;
}
.st-key-cover > * { width: auto; flex: none; }
.dn-cover-brand { display: flex; align-items: center; gap: 10px; color: #fff6e2; font: 36px Georgia, 'Noto Serif', serif; letter-spacing: -1.2px; }
.dn-cover-brand svg { width: 42px; height: 42px; flex: none; }
.dn-cover-title { color: #fff6e2; font: clamp(35px, 4.1vw, 65px)/1.08 Georgia, 'Noto Serif', serif; letter-spacing: -1.5px; text-align: center; }
.dn-cover-title em { color: #f0cf93; }
.st-key-cover [data-testid="stImage"] { position: relative; width: min(31vw, 36vh, 345px); }
.st-key-cover [data-testid="stImage"] img {
    width: 100%; aspect-ratio: 1 / 1.1; object-fit: cover; object-position: 80% center;
    border-radius: 50% 50% 5px 5px / 46% 46% 5px 5px; outline: 1px solid #ebcf90; outline-offset: 7px;
}
.st-key-cover [data-testid="stImage"]::before, .st-key-cover [data-testid="stImage"]::after {
    content: "✧"; color: #f3d396; position: absolute; font-size: 32px; top: 15%; left: -16%; z-index: 1;
}
.st-key-cover [data-testid="stImage"]::after { top: 70%; left: auto; right: -20%; font-size: 41px; }
.st-key-cover [data-testid="stElementToolbar"] { display: none; }

/* Sign-in */
.dn-login h1 { color: var(--dn-text); font: clamp(34px, 3.5vw, 49px)/1.15 Georgia, 'Noto Serif', serif; letter-spacing: -1.65px; margin: 18px 0; padding: 0; }
body .dn-login p { color: var(--dn-text-muted); font-size: 17px; line-height: 1.7; margin: 0 0 12px; }
.dn-login-stamp {
    display: flex; align-items: center; gap: 13px; color: var(--dn-text-muted); font-size: 12px; font-weight: 600;
    letter-spacing: 2px; text-transform: uppercase;
}
.dn-login-stamp::after { content: ""; width: 44px; height: 1px; background: var(--dn-gold); }

@media (max-width: 810px) {
    body [data-testid="stMainBlockContainer"] { margin-left: 0; width: 100%; padding: 0 22px 16px; }
    .st-key-cover {
        position: relative; inset: auto; width: calc(100% + 44px); max-width: none; margin: 0 -22px; height: clamp(175px, 27dvh, 260px);
        align-items: flex-start; gap: 14px; padding: 22px 5%;
    }
    .st-key-cover::before { display: none; }
    .dn-cover-brand { font-size: 23px; }
    .dn-cover-brand svg { width: 31px; height: 31px; }
    .dn-cover-title { font-size: clamp(25px, 6vw, 40px); text-align: left; }
    .st-key-cover > :has([data-testid="stImage"]) { position: absolute; right: 7%; top: 50%; transform: translateY(-50%); }
    .st-key-cover [data-testid="stImage"] { width: min(28vw, 17dvh); }
    .st-key-cover [data-testid="stImage"]::before, .st-key-cover [data-testid="stImage"]::after { display: none; }
    .st-key-cover [data-testid="stImage"] img { outline-offset: 4px; }
    [data-testid="stLayoutWrapper"]:has(> .st-key-login_card) { justify-content: flex-start; }
    .dn-login-stamp { display: none; }
    .dn-login h1 { font-size: 35px; margin: 4px 0 10px; }
    body .dn-login p { font-size: 16px; }
}
"""


def _google_button_css() -> str:
    """Google's own button colours and "G": https://developers.google.com/identity/branding-guidelines"""
    if theme_colors()["dark"]:
        fill, stroke, text, logo = "#131314", "#8e918f", "#e3e3e3", "google-g-dark.png"
    else:
        fill, stroke, text, logo = "#ffffff", "#747775", "#1f1f1f", "google-g-light.png"
    return f"""
body .st-key-google_signin_btn button, body .st-key-google_signin_btn button:hover {{
    background: {fill}; border: 1px solid {stroke}; color: {text}; border-radius: 13px; min-height: 53px; gap: 10px;
}}
body .st-key-google_signin_btn button p {{ color: {text}; font: 500 16px/20px 'Google Sans', Roboto, 'Segoe UI', Arial, sans-serif; }}
.st-key-google_signin_btn button > div {{ flex: 0 1 auto; width: auto; }}
.st-key-google_signin_btn button::before {{
    content: ""; width: 24px; height: 24px; flex: none; background: url("{image_uri(logo)}") center / contain no-repeat;
}}
"""
