"""Theme names, colours and all of the app's CSS.

`apply_theme()` is called once per run, at the top of app.py. To change a colour,
edit THEMES; the CSS below only uses the variables defined there.
"""
import streamlit as st

from dainandini.core.brand import MOODS, data_uri, face_svg, image_uri, logo_svg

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

_browser = st.components.v2.component(
    "dainandini_browser",
    js="""
export default function ({ data }) {
    const secure = location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `${data.cookie}=${data.theme}; path=/; max-age=31536000; SameSite=Lax${secure}`;

    // On phones the sidebar covers the page, so close it after a choice. Streamlit can
    // reopen it while the page is still updating, so check a few times.
    const clicks = window.dainandiniSidebarClicks ?? 0;
    window.dainandiniSidebarClicks = data.clicks;
    if (data.clicks <= clicks || !window.matchMedia("(max-width: 768px)").matches) return;
    const close = (checks) => {
        if (document.querySelector('[data-testid="stSidebar"][aria-expanded="true"]')) {
            document.querySelector('[data-testid="stSidebarCollapseButton"] button')?.click();
        }
        if (checks > 0) setTimeout(() => close(checks - 1), 250);
    };
    close(3);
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


def sync_browser():
    """Remember the theme in a cookie, and close the sidebar on phones after a choice.

    The cookie makes the theme survive a reload and work before sign-in.
    """
    with st.container(key="browser_sync"):
        _browser(
            data={"cookie": THEME_COOKIE, "theme": current_theme(), "clicks": st.session_state.get("sidebar_clicks", 0)},
            key="browser_sync_component",
        )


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
    st.html(f"<style>:root {{\ncolor-scheme: {scheme};\n{variables}\n}}\n{BASE_CSS}\n{_swatch_css()}\n{_mood_css()}\n{page_css}</style>")


BASE_CSS = """
/* ---------- Page ---------- */
.stApp { background: var(--dn-page); color: var(--dn-text); font-family: 'Segoe UI', system-ui, Roboto, Arial, sans-serif; }
body :is(p, li, label, input, textarea, button, h4, h5) { font-family: 'Segoe UI', system-ui, Roboto, Arial, sans-serif; }
body [data-testid="stHeader"] { background: transparent; }
/* The header lies over the top bar: let clicks through, except on the header's own buttons */
body [data-testid="stHeader"], body [data-testid="stToolbar"] { pointer-events: none; }
body [data-testid="stHeader"] :is(button, a), body [data-testid="stToolbarActions"], body [data-testid="stMainMenu"] { pointer-events: auto; }
body [data-testid="stHeader"] button, body [data-testid="stHeader"] button * { color: var(--dn-text); }
body [data-testid="stMainBlockContainer"] { display: flex; flex-direction: column; min-height: 100%; padding: 0 28px 18px; max-width: none; }
body .stMain:has([data-testid="stBottom"]) [data-testid="stMainBlockContainer"] { min-height: 0; flex: none; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] { flex: 1; }
[data-testid="stLayoutWrapper"]:has(> .st-key-browser_sync) { display: none; }
body [data-testid="stCaptionContainer"], body [data-testid="stCaptionContainer"] * { color: var(--dn-text-muted); opacity: 1; }
.dn-muted { color: var(--dn-text-muted); }

/* Streamlit's own text colour comes from the light base theme, so let ours through everywhere */
body [data-testid="stElementContainer"], body [data-testid="stLayoutWrapper"], body [data-testid="stVerticalBlock"],
body [data-testid="stHorizontalBlock"], body [data-testid="stColumn"], body [data-testid="stMainBlockContainer"], body [data-testid="stChatMessageContent"],
body [data-testid="stMarkdownContainer"], body [data-testid="stMarkdownContainer"] :is(p, li, ul, ol, h1, h2, h3, h4, strong, em),
body [data-testid="stDialog"] [role="dialog"] :not(button, button *), body [data-testid="stChatMessage"], body [data-testid="stWidgetLabel"],
body [data-testid="stText"], body [data-testid="stText"] *, body [data-testid="stSpinner"] * { color: inherit; }
body .stMain, body [data-testid="stBottom"], body [data-testid="stDialog"] { color: var(--dn-text); }

/* Streamlit pulls the next element up after Markdown; our own blocks don't need that */
[data-testid="stMarkdownContainer"]:has(> [class^="dn-"]) { margin-bottom: 0; }

/* ---------- Headings ---------- */
body [data-testid="stMarkdownContainer"] :is(h1, h2, h3), body [data-testid="stDialog"] h2 { font-family: Georgia, 'Noto Serif', serif; font-weight: 400; letter-spacing: -0.55px; }
body [data-testid="stMarkdownContainer"] h2 { font-size: 26px; padding: 0; }
body [data-testid="stMarkdownContainer"] h3 { font-size: 22px; }
body [data-testid="stDialog"] h2 { font-size: 26px; }
body [data-testid="stDialog"] h2 * { font: inherit; letter-spacing: inherit; }

body [data-testid="stHeaderActionElements"] { display: none; }

/* ---------- Buttons ---------- */
body button[data-testid^="stBaseButton-"] { border-radius: 10px; min-height: 42px; }
body [data-testid="stBaseButton-secondary"] { background: var(--dn-surface); color: var(--dn-text); border: 1px solid var(--dn-border); }
body [data-testid="stBaseButton-secondary"]:hover { background: var(--dn-surface-high); color: var(--dn-text); border-color: var(--dn-border); }
body [data-testid="stBaseButton-tertiary"] { color: var(--dn-text); padding: 4px 12px; }
body [data-testid="stBaseButton-tertiary"]:hover { background: var(--dn-surface-high); color: var(--dn-text); }
body [data-testid="stBaseButton-primary"] { background: var(--dn-primary); color: var(--dn-on-primary); border: none; }
body [data-testid="stBaseButton-primary"]:hover { background: var(--dn-primary); color: var(--dn-on-primary); filter: brightness(1.13); }
body [data-testid="stBaseButton-primary"]:disabled { opacity: 0.45; }
body button:focus-visible { outline: 2px solid var(--dn-gold); outline-offset: 2px; }
body :is(.st-key-leave_confirm_btn, .st-key-delete_all_btn) button { color: var(--dn-danger); }
body :is(.st-key-delete_actions, .st-key-delete_all_actions) [data-testid="stBaseButton-primary"] { background: #b3261e; color: #ffffff; }

/* ---------- Inputs ---------- */
body [data-testid="stTextInputRootElement"], body [data-testid="stTextAreaRootElement"], body [data-testid="stDateInputField"] {
    background: var(--dn-page); border: 1px solid var(--dn-border); border-radius: 10px; color: var(--dn-text);
}
body :is([data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"]):focus-within { border-color: var(--dn-gold); }
body :is([data-testid="stTextInput"], [data-testid="stTextArea"], [data-testid="stDateInput"]) :is(input, textarea, [role="spinbutton"]) { background: transparent; color: var(--dn-text); caret-color: var(--dn-text); }
body :is(input, textarea)::placeholder { color: var(--dn-text-muted); opacity: 1; }

/* Date picker, attached to the page body */
body [data-testid="stDateInputCalendar"] { background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 12px; }
body [data-testid="stDateInputCalendar"] * { color: var(--dn-text); }
body [data-testid="stDateInputCalendar"] [data-disabled="true"] { color: var(--dn-text-muted); opacity: 0.5; }
body [data-testid="stDateInputCalendar"] [data-selected="true"] { background: var(--dn-primary); color: var(--dn-on-primary); }
body [role="listbox"] { background: var(--dn-surface); }
body [role="option"] { color: var(--dn-text); }
body [role="option"]:is(:hover, [aria-selected="true"]) { background: var(--dn-surface-high); }

/* Messages and toasts */
body [data-testid="stAlertContainer"] { background: var(--dn-surface-high); border: 1px solid var(--dn-gold); color: var(--dn-text); border-radius: 12px; }
body [data-testid="stAlertContainer"] * { color: var(--dn-text); }
body [data-testid="stToast"] { background: var(--dn-sidebar); color: #fff8ec; border: 1px solid var(--dn-border); border-radius: 14px; }
body [data-testid="stToast"] * { color: #fff8ec; }

/* ---------- Dialogs ----------
   These are attached to the page body, outside .stApp, so they need their own rules. */
body [data-testid="stDialog"] { background: #101f1a66; backdrop-filter: blur(4px); font-family: 'Segoe UI', system-ui, Roboto, Arial, sans-serif; }
body [data-testid="stDialog"] [role="dialog"] { background: var(--dn-surface); color: var(--dn-text); border: 1px solid var(--dn-border); border-radius: 19px; }
body [data-testid="stDialog"] > div { background: transparent; }
body [data-testid="stDialog"] button[aria-label="Close"], body [data-testid="stDialog"] button[aria-label="Close"] * { color: var(--dn-text); }
body [data-testid="stText"] { font-family: inherit; white-space: pre-wrap; }

/* ---------- Theme picker ---------- */
body .st-key-theme_grid button { flex-direction: column; gap: 8px; height: auto; padding: 9px; background: none; color: var(--dn-text); border: 1px solid var(--dn-border); }
body .st-key-theme_grid button[data-testid="stBaseButton-primary"] { background: var(--dn-surface-high); color: var(--dn-text); outline: 2px solid var(--dn-primary-text); }
.st-key-theme_grid button::before {
    content: ""; display: block; width: 100%; height: 72px; flex: none; border-radius: 7px;
    background-size: 100% 100%; border: 1px solid #8883;
}

/* ---------- Sidebar ---------- */
body [data-testid="stSidebar"] { background: var(--dn-sidebar); color: #fff8ec; border: 0; }
/* The close button has its own space to the right of the name, level with it and always visible */
body [data-testid="stSidebarHeader"] { position: absolute; top: 24px; right: 10px; z-index: 2; width: 36px; height: 36px; min-height: 0; margin: 0; padding: 0; }
[data-testid="stSidebarHeader"] [data-testid="stLogoSpacer"] { display: none; }
body [data-testid="stSidebarCollapseButton"] { display: block; visibility: visible; opacity: 1; width: 36px; height: 36px; margin: 0; }
body [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button[data-testid^="stBaseButton-"] { display: grid; place-items: center; width: 36px; height: 36px; min-height: 0; margin: 0; padding: 0; border-radius: 10px; background: transparent; }
body [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button[data-testid^="stBaseButton-"]:hover { background: #ffffff1c; }
body [data-testid="stSidebarHeader"] button, body [data-testid="stSidebarHeader"] button * { color: #fff8ec; }
body [data-testid="stSidebarContent"] { display: flex; flex-direction: column; }
body [data-testid="stSidebarUserContent"] { flex: 1; display: flex; flex-direction: column; padding: 22px 15px 0; width: 100%; box-sizing: border-box; }
body [data-testid="stSidebarContent"] { padding: 0; overflow-x: hidden; }
[data-testid="stSidebarUserContent"] > div, [data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] { flex: 1; display: flex; flex-direction: column; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 2px; }
.dn-brand { display: flex; align-items: center; gap: 8px; height: 40px; margin: 0 38px 26px 2px; color: #fff8ec; font: bold 25px Georgia, 'Noto Serif', serif; letter-spacing: -1.1px; }
.dn-brand svg { width: 37px; height: 36px; flex: none; }
body [data-testid="stSidebar"] button[data-testid^="stBaseButton-"] { color: #fff8ec; border: 0; background: transparent; justify-content: flex-start; min-height: 44px; padding: 8px 13px; }
[data-testid="stSidebar"] button[data-testid^="stBaseButton-"] > div, [data-testid="stSidebar"] button[data-testid^="stBaseButton-"] > div > div { justify-content: flex-start; min-width: 0; max-width: 100%; }
body [data-testid="stSidebar"] button[data-testid^="stBaseButton-"]:hover,
body [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] { background: #ffffff1c; color: #fff8ec; }
body [data-testid="stSidebar"] .st-key-new_btn button, body [data-testid="stSidebar"] .st-key-new_btn button:hover { background: #fff8ea; color: #1f2c36; justify-content: center; margin-bottom: 12px; }
[data-testid="stSidebar"] .st-key-new_btn button > div { justify-content: center; }
body [data-testid="stSidebar"] .st-key-new_btn button:hover { background: #ecdfcc; }
[data-testid="stSidebar"] button [data-testid="stMarkdownContainer"] { min-width: 0; overflow: hidden; }
[data-testid="stSidebar"] button [data-testid="stIconMaterial"] { flex: none; }
body [data-testid="stSidebar"] button p { font-size: 15px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.st-key-history { border-top: 1px solid #ffffff25; margin-top: 14px; padding-bottom: 12px; }
body [data-testid="stSidebar"] .st-key-history button[data-testid^="stBaseButton-"] { min-height: 38px; }
body [data-testid="stSidebar"] .st-key-history button p { font-size: 14px; }
.dn-side-note { color: #fff8ecc2; font-size: 13px; margin: 18px 13px 4px; }
[data-testid="stSidebar"] .st-key-account { position: sticky; bottom: 0; margin-top: auto; padding: 10px 0 14px; background: var(--dn-sidebar); border-top: 1px solid #ffffff26; width: 100%; }
body [data-testid="stSidebar"] .st-key-account button { gap: 13px; }
body [data-testid="stSidebar"] .st-key-account button::before {
    display: grid; place-items: center; width: 33px; height: 33px; flex: none; border-radius: 50%;
    background: #e8d6bc; color: #61442a; font: 17px Georgia, 'Noto Serif', serif;
}

/* ---------- Top bar ---------- */
[data-testid="stLayoutWrapper"]:has(> .st-key-topbar) { position: sticky; top: 0; z-index: 5; padding-bottom: 4px; background: var(--dn-page); box-shadow: 0 -8px 0 var(--dn-page); }
body .st-key-topbar { flex-wrap: nowrap; gap: 6px; min-height: 56px; box-sizing: border-box; padding: 0; border-bottom: 1px solid var(--dn-border); box-shadow: 0 3px 0 -1px var(--dn-page), 0 3px 0 0 var(--dn-border); }
body .st-key-topbar button[data-testid^="stBaseButton-"] { min-height: 38px; padding-top: 4px; padding-bottom: 4px; }
body .stApp:has([data-testid="stExpandSidebarButton"]) .st-key-topbar { padding-left: 36px; }
/* Streamlit's header shares the row with the top bar */
body [data-testid="stHeader"], body [data-testid="stToolbar"] { height: 56px; min-height: 0; }
/* Hosts such as Streamlit Community Cloud put their own buttons in that header: Fork and GitHub
   for visitors, and Share, star and edit too for the owner. Leave room for them on the right. */
body .stApp:has([data-testid="stToolbarActionButton"], [data-testid="stMainMenu"]) .st-key-topbar { padding-right: 92px; }
body .stApp:has([data-testid="stToolbarActionButton"]:nth-child(3)) .st-key-topbar { padding-right: 200px; }
body .stApp:has([data-testid="stToolbarActionButton"]:nth-child(5), [data-testid="stToolbarActionButton"]:nth-child(3) ~ [data-testid="stMainMenu"]) .st-key-topbar { padding-right: 250px; }
@media (max-width: 1000px) {
    /* No room beside them: two slim rows */
    body .stApp:has([data-testid="stToolbarActionButton"], [data-testid="stMainMenu"]) :is([data-testid="stHeader"], [data-testid="stToolbar"]) { height: 42px; }
    body .stApp:has([data-testid="stToolbarActionButton"], [data-testid="stMainMenu"]) [data-testid="stLayoutWrapper"]:has(> .st-key-topbar) { padding-top: 40px; }
    body .stApp:has([data-testid="stToolbarActionButton"], [data-testid="stMainMenu"]) .st-key-topbar.st-key-topbar { min-height: 44px; padding-left: 0; padding-right: 0; }
}
.st-key-topbar > * { flex: none; }
.st-key-topbar > :has(> .st-key-topbar_title) { flex: 1; min-width: 0; }
body .st-key-topbar_title [data-testid="stText"], body .st-key-topbar_title [data-testid="stText"] * { font: 20px Georgia, 'Noto Serif', serif; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.st-key-topbar button p { white-space: nowrap; }

/* ---------- Public demo ---------- */
.dn-demo { background: var(--dn-surface-high); border-radius: 10px; color: var(--dn-text); font-size: 14px; padding: 7px 14px; text-align: center; }
/* In a demo conversation this note stands where the message box would be */
body [data-testid="stBottomBlockContainer"]:has(.dn-demo-note)::after { display: none; }
.dn-demo-note { border-top: 1px solid var(--dn-border); color: var(--dn-text-muted); font-size: 13px; line-height: 18px; padding-top: 8px; text-align: center; }
body [data-testid="stLinkButton"] a { background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 10px; color: var(--dn-text); min-height: 42px; }
body [data-testid="stLinkButton"] a * { color: inherit; }
body [data-testid="stLinkButton"] a:hover { background: var(--dn-surface-high); }
.dn-sample { display: inline-block; border: 1px solid var(--dn-gold); border-radius: 999px; color: var(--dn-text); font: 600 12px 'Segoe UI', system-ui, Roboto, Arial, sans-serif; padding: 2px 9px; }
body .stApp textarea:disabled, body .stApp textarea:disabled::placeholder { -webkit-text-fill-color: var(--dn-text-muted); opacity: 1; cursor: not-allowed; }
body [data-testid="stPills"] button { background: var(--dn-surface); border: 1px solid var(--dn-border); color: var(--dn-text); }
body [data-testid="stPills"] button:is([aria-checked="true"], [kind="pillsActive"]) { background: var(--dn-surface-high); border-color: var(--dn-primary-text); }

/* ---------- Composer ---------- */
body [data-testid="stChatInput"] > div {
    background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 18px; padding: 8px 10px;
    box-shadow: 0 6px 24px #3024190a;
}
body [data-testid="stChatInput"] { background: transparent; border: 0; }
body [data-testid="stChatInput"] > div:focus-within { border-color: var(--dn-gold); }
/* One line that grows to five */
body [data-testid="stChatInput"] textarea { color: var(--dn-text); caret-color: var(--dn-text); font: 17px/24px Georgia, 'Noto Serif', serif; padding: 0 4px; background: transparent; max-height: 120px; }
/* The empty page has a larger one, ruled like paper */
body .st-key-welcome [data-testid="stChatInput"] > div {
    padding: 16px 18px 12px; box-shadow: 0 4px 0 -2px var(--dn-surface), 0 5px 0 -2px var(--dn-border), 0 12px 35px #3024190a;
}
body .st-key-welcome [data-testid="stChatInput"] textarea {
    font-size: 19px; line-height: 31px; max-height: none;
    background: repeating-linear-gradient(transparent 0 30px, var(--dn-border) 30px 31px) local;
}
body [data-testid="stChatInput"] textarea::placeholder { color: var(--dn-text-muted); font-style: italic; }
body [data-testid="stChatInputFileUploadButton"] button, body [data-testid="stChatInputMicButton"] {
    width: 39px; height: 39px; border-radius: 50%; background: var(--dn-page); border: 1px solid var(--dn-border); color: var(--dn-text-muted);
    display: grid; place-items: center;
}
body [data-testid="stChatInputFileUploadButton"], body [data-testid="stChatInputFileUploadButton"] > div { width: 39px; height: 39px; }
body :is([data-testid="stChatInputFileUploadButton"] button, [data-testid="stChatInputMicButton"]):hover { background: var(--dn-surface-high); color: var(--dn-text); }
body [data-testid="stChatInputSubmitButton"] { width: 39px; height: 39px; border-radius: 50%; background: var(--dn-primary); color: var(--dn-on-primary); }
body [data-testid="stChatInputSubmitButton"]:disabled { background: var(--dn-primary); color: var(--dn-on-primary); opacity: 0.6; }
body [data-testid="stFileChip"] { background: var(--dn-surface-high); }
body [data-testid="stFileChip"] * { color: var(--dn-text); }

/* ---------- Empty journal ---------- */
[data-testid="stLayoutWrapper"]:has(> .st-key-welcome) { flex: 1; justify-content: center; }
body .st-key-welcome { max-width: 780px; margin: 0 auto; width: 100%; flex: none; height: auto; gap: 14px; padding: 12px 0 6vh; }
.dn-welcome { text-align: center; }
.dn-welcome svg { width: 68px; height: 68px; }
.dn-date { display: flex; justify-content: center; align-items: center; gap: 13px; margin: 14px 0; color: var(--dn-text-muted); font-size: 13px; letter-spacing: 1.5px; text-transform: uppercase; }
.dn-date::before, .dn-date::after { content: ""; height: 1px; width: 44px; background: var(--dn-gold); }
body [data-testid="stMarkdownContainer"] .dn-welcome h1 { color: var(--dn-text); font-size: clamp(31px, 3.4vw, 48px); line-height: 1.2; letter-spacing: -1.35px; padding: 0; margin: 0 0 18px; }
body .dn-welcome h1 em { color: var(--dn-primary-text); }
body .st-key-chips { gap: 10px; margin-top: 10px; }
body .st-key-chips button[data-testid^="stBaseButton-"] { border-radius: 30px; min-height: 40px; padding: 6px 15px; }
body .st-key-chips button p { font-size: 14px; }
.st-key-chip_0 [data-testid="stIconMaterial"] { color: #c17c33; }
.st-key-chip_1 [data-testid="stIconMaterial"] { color: #b86158; }
.st-key-chip_2 [data-testid="stIconMaterial"] { color: #8480ba; }
.dn-footer { color: var(--dn-text-muted); font-size: 13px; text-align: center; }

/* ---------- Conversation ---------- */
body .st-key-thread { max-width: 780px; margin: 0 auto; width: 100%; padding: 12px 0; }
body [data-testid="stChatMessage"] { background: transparent; padding: 6px 0; gap: 14px; }
body [data-testid="stChatMessage"] [data-testid="stVerticalBlock"] { gap: 6px; }
body [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p { font: 19px/1.65 Georgia, 'Noto Serif', serif; }
body [data-testid="stChatMessage"] img:not([data-testid="stImage"] img) { background: transparent; border-radius: 0; }
body [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    align-self: flex-end; margin-left: auto; width: fit-content; max-width: 84%; padding: 13px 20px;
    background: var(--dn-surface-high); border-radius: 22px 22px 4px 22px;
}
body [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stMarkdownContainer"] p { font: 17px/1.7 'Segoe UI', system-ui, Roboto, Arial, sans-serif; }
[data-testid="stChatMessageAvatarUser"] { display: none; }
body [data-testid="stBottom"], body [data-testid="stBottom"] > div { background: var(--dn-page); }
body [data-testid="stBottomBlockContainer"] { max-width: 836px; margin: 0 auto; padding: 6px 28px 8px; }
body [data-testid="stBottomBlockContainer"]::after { content: "For reflection only, not medical advice."; display: block; margin-top: 5px; color: var(--dn-text-muted); font-size: 12px; line-height: 16px; text-align: center; }

/* ---------- Pages ---------- */
body .st-key-page { max-width: 1000px; margin: 0 auto; width: 100%; padding: 18px 0 30px; gap: 20px; }
body .st-key-page_narrow { max-width: 760px; margin: 0 auto; width: 100%; padding: 18px 0 30px; }
body [data-testid="stMarkdownContainer"] .dn-page h1 { font-size: clamp(31px, 3.4vw, 46px); letter-spacing: -1.5px; padding: 0; margin: 0 0 12px; }
body [data-testid="stMarkdownContainer"] .dn-page h2 { font-size: 24px; margin: 0; }
.dn-page p { margin: 0 0 18px; }
.dn-card, body :is(.st-key-digest, .st-key-shift_card) { background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 19px; padding: 22px 24px; }
.dn-card small { color: var(--dn-text-muted); font-size: 14px; }
.dn-card strong { display: block; margin-top: 6px; font: 26px Georgia, 'Noto Serif', serif; }
.dn-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 20px; }
.dn-two { display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 20px; }
.dn-bars { display: flex; align-items: flex-end; height: 196px; gap: 10px; }
.dn-bars div { flex: 1; text-align: center; font-size: 14px; }
.dn-bars span { display: block; max-width: 50px; margin: 4px auto; background: var(--dn-petal); border-radius: 7px 7px 0 0; }
.dn-themes { margin: 14px 0; }
.dn-themes div { display: flex; justify-content: space-between; gap: 10px; padding: 7px 0; overflow-wrap: anywhere; }
body .st-key-shift_note { background: var(--dn-surface-high); border-radius: 12px; padding: 14px; gap: 6px; }
body :is(.st-key-digest, .st-key-shift_card) [data-testid="stMarkdownContainer"]:has(> h2) { margin-bottom: 0; }
.dn-note { line-height: 1.6; overflow-wrap: anywhere; }

/* ---------- Crisis helplines ---------- */
.dn-helplines { color: var(--dn-text-muted); font-size: 12px; line-height: 16px; text-align: center; }
.dn-helplines-box { background: var(--dn-surface-high); border: 1px solid var(--dn-gold); border-radius: 12px; color: var(--dn-text); padding: 14px 16px; line-height: 1.6; }
.dn-helplines-box ul { margin: 6px 0 0; padding-left: 20px; }
body :is(.dn-helplines, .dn-helplines-box) a { color: var(--dn-primary-text); font-weight: 600; text-decoration: underline; white-space: nowrap; }

/* ---------- Entry lists ---------- */
body [class*="st-key-entry_list_"] { background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 19px; padding: 0 20px; gap: 0; }
body [class*="st-key-entry_row_"] { position: relative; gap: 0; }
[data-testid="stLayoutWrapper"]:has(> [class*="st-key-entry_row_"]) + [data-testid="stLayoutWrapper"] { border-top: 1px solid var(--dn-border); }
.dn-row { display: flex; align-items: center; gap: 15px; padding: 15px 0; }
.dn-row svg { width: 34px; height: 34px; flex: none; }
.dn-row div { flex: 1; min-width: 0; }
.dn-row b { display: block; font: 19px Georgia, 'Noto Serif', serif; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dn-row span { display: block; color: var(--dn-text-muted); font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dn-row small { color: var(--dn-text-muted); flex: none; }
body [class*="st-key-entry_row_"] [data-testid="stElementContainer"]:has(button) { position: absolute; inset: 0; width: 100%; }
[class*="st-key-entry_row_"] [data-testid="stButton"] { height: 100%; width: 100%; }
body [class*="st-key-entry_row_"] button, body [class*="st-key-entry_row_"] button:hover { width: 100%; height: 100%; background: transparent; border: 0; color: transparent; }
body [class*="st-key-entry_row_"]:hover b { color: var(--dn-primary-text); }

/* ---------- Calendar ---------- */
body :is(.st-key-calendar_head, .st-key-calendar_month, .st-key-calendar_day_head) { flex-wrap: nowrap; }
body .st-key-calendar_head h1 { margin: 0 !important; }
body :is(.st-key-calendar_month, .st-key-calendar_day_head) [data-testid="stMarkdownContainer"] { margin: 0; }
body .st-key-calendar_card { background: var(--dn-surface); border: 1px solid var(--dn-border); border-radius: 19px; padding: 20px 22px; }
body .st-key-calendar_grid { gap: 6px; }
body .st-key-calendar_grid [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; gap: 6px; }
body .st-key-calendar_grid [data-testid="stColumn"] { min-width: 0; flex: 1 1 0; }
.dn-weekdays { display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px; text-align: center; color: var(--dn-text-muted); }
body .st-key-calendar_grid button { min-height: 62px; flex-direction: column; gap: 2px; padding: 4px 0; justify-content: center; }
.st-key-calendar_grid button > div { flex: none; }
body .st-key-calendar_grid button[data-testid="stBaseButton-secondary"] { background: var(--dn-surface-high); border: 1px solid var(--dn-primary-text); }
body .st-key-calendar_grid button:disabled { color: var(--dn-text-muted); opacity: 0.55; }
.st-key-calendar_grid button::after { width: 23px; height: 23px; flex: none; line-height: 23px; background: center / contain no-repeat; }

/* ---------- Mood buttons ---------- */
body .st-key-moods [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; gap: 7px; }
body .st-key-moods [data-testid="stColumn"] { min-width: 0; flex: 1 1 0; }
body .st-key-moods button { flex-direction: column; gap: 4px; padding: 9px 2px; border-radius: 13px; background: none; color: var(--dn-text); border: 1px solid var(--dn-border); }
body .st-key-moods button[data-testid="stBaseButton-primary"] { background: var(--dn-surface-high); color: var(--dn-text); border: 2px solid var(--dn-primary-text); }
body .st-key-moods button p { font-size: 13px; }
.st-key-moods button::before { content: ""; width: 31px; height: 31px; flex: none; background: center / contain no-repeat; }

@media (max-width: 900px) {
    .dn-stats { grid-template-columns: 1fr 1fr; }
    .dn-two { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
    body [data-testid="stMainBlockContainer"] { padding: 0 13px 14px; }
    body .st-key-topbar_title [data-testid="stText"], body .st-key-topbar_title [data-testid="stText"] * { font-size: 15px; }
    body .st-key-topbar button { padding: 6px 9px; min-width: 0; }
    body :is(.st-key-theme_btn, .st-key-about_demo_btn) button p { display: none; }
    .st-key-save_btn button :has(> [data-testid="stIconMaterial"]), .st-key-save_btn [data-testid="stIconMaterial"] { display: none; }
    body .st-key-topbar { gap: 0; }
    .st-key-topbar button p { font-size: 13px; }
    .dn-welcome svg { width: 50px; height: 50px; }
    body .st-key-chips button p { font-size: 13px; }
    .dn-footer { font-size: 12px; }
    .dn-card, body :is(.st-key-digest, .st-key-shift_card) { padding: 16px; }
    .dn-bars { gap: 4px; }
    body .st-key-calendar_card { padding: 14px 8px; }
    body .st-key-calendar_grid, body .st-key-calendar_grid [data-testid="stHorizontalBlock"], .dn-weekdays { gap: 3px; }
    body [class*="st-key-entry_list_"] { padding: 0 14px; }
    body [data-testid="stBottomBlockContainer"] { padding: 6px 13px 8px; }
    body .st-key-welcome [data-testid="stChatInput"] > div { padding: 12px; }
    .dn-demo-note { font-size: 12px; }
    /* Community Cloud's badges cover the bottom right corner; keep the helplines clear of them */
    body [data-testid="stBottomBlockContainer"]:has(.dn-demo-note) { padding-bottom: 52px; }
    body .stMain [data-testid="stMainBlockContainer"]:has(.dn-demo) { flex: none; padding-bottom: 52px; }
}
"""

LOGIN_CSS = """
[data-testid="stSidebar"], [data-testid="stExpandSidebarButton"] { display: none; }
body [data-testid="stMainBlockContainer"] {
    display: flex; flex-direction: column; min-height: 100dvh; max-width: none; margin-left: 47%; width: 53%; padding: 25px 36px;
}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] { flex: 1; }
body .st-key-login_theme_btn { align-self: flex-end; width: auto; }
[data-testid="stLayoutWrapper"]:has(> .st-key-login_card) { flex: 1; justify-content: center; }
body .st-key-login_card { flex: none; height: auto; max-width: 398px; margin: 0 auto; width: 100%; }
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
body [data-testid="stMarkdownContainer"] .dn-login h1 { color: var(--dn-text); font: clamp(34px, 3.5vw, 49px)/1.15 Georgia, 'Noto Serif', serif; letter-spacing: -1.65px; margin: 18px 0; padding: 0; }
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
    body [data-testid="stMarkdownContainer"] .dn-login h1 { font-size: 35px; margin: 4px 0 10px; }
    body .dn-login p { font-size: 16px; }
}
/* Below the host's own buttons, as for the top bar */
body .stApp:has([data-testid="stToolbarActionButton"], [data-testid="stMainMenu"]) [data-testid="stMainBlockContainer"] { padding-top: 60px; }
"""


def _mood_css() -> str:
    """Faces above the mood names in the save dialog."""
    return "\n".join(
        f'.st-key-mood_{mood} button::before {{ background-image: url("{data_uri(face_svg(mood))}"); }}' for mood in MOODS
    )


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
