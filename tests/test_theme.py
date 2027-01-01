"""Six themes: same tokens, one CSS injection, readable text, remembered choice."""
import re
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import brand
import theme
from conftest import ROOT


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(a, b):
    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_theme_list():
    names = [t["name"] for t in theme.THEMES.values()]
    assert names == ["Ink & Ivory", "Rosewood", "Forest", "Midnight", "Warm Charcoal", "Obsidian Flame"]
    assert theme.THEMES[theme.DEFAULT_THEME]["name"] == "Ink & Ivory"
    assert len({tuple(t) for t in theme.THEMES.values()}) == 1


def test_css_only_uses_defined_variables():
    css = theme.BASE_CSS + theme.LOGIN_CSS
    # Browsers silently drop the whole style tag if the CSS contains "<"
    assert "<" not in css + theme._swatch_css()
    used = set(re.findall(r"var\(--dn-([a-z-]+)\)", css))
    assert used and used <= theme.THEMES[theme.DEFAULT_THEME].keys()


@pytest.mark.parametrize("slug", theme.THEMES)
def test_text_is_readable(slug):
    colors = theme.THEMES[slug]
    for surface in ("page", "surface", "surface-raised", "surface-high"):
        for text in ("text", "text-muted", "primary-text", "danger"):
            assert contrast(colors[text], colors[surface]) >= 4.5, (text, surface)
    assert contrast(colors["on-primary"], colors["primary"]) >= 4.5
    assert contrast("#fff8ec", colors["sidebar"]) >= 7


def test_choosing_a_theme_sticks_and_css_is_injected_once(app):
    app.at.run()
    # AppTest reruns the whole page, not only the dialog, so press both buttons at once
    app.at.button(key="theme_btn").click().run()
    app.at.button(key="theme_btn").click()
    app.at.button(key="theme_night").click().run()
    for _ in range(2):
        styles = [h.proto.body for h in app.at.get("html") if "--dn-page:" in h.proto.body]
        assert len(styles) == 1 and "--dn-page: #1c1e2a" in styles[0]
        app.at.run()
    assert app.at.session_state["theme"] == "night"


@pytest.mark.parametrize("cookie, expected", [("forest", "forest"), ("nonsense", "ink"), (None, "ink")])
def test_theme_is_remembered_by_the_browser(cookie, expected):
    fake = SimpleNamespace(session_state=SimpleNamespace(), context=SimpleNamespace(
        cookies={theme.THEME_COOKIE: cookie} if cookie else {}))
    fake.session_state.get = lambda name: getattr(fake.session_state, name, None)
    with patch.object(theme, "st", fake):
        assert theme.current_theme() == expected


def test_assets_exist_and_reach_git_and_the_container():
    files = ["logo.svg", "landscape.webp", "google-g-light.png", "google-g-dark.png"]
    assert all((brand.ASSETS / f).is_file() for f in files)
    ignored = subprocess.run(["git", "check-ignore", *[f"assets/{f}" for f in files]], cwd=ROOT, capture_output=True)
    assert ignored.stdout == b""
    for name in (".dockerignore", ".gcloudignore"):
        rules = (ROOT / name).read_text(encoding="utf-8").split()
        assert not {"assets", "assets/", "*.svg", "*.png", "*.webp"} & set(rules)


def test_mood_faces():
    assert list(brand.MOODS) == [1, 2, 3, 4, 5]
    for mood, name in brand.MOODS.items():
        assert f'aria-label="{name}"' in brand.face_svg(mood)


def test_top_bar_stays_clear_of_the_hosts_toolbar():
    """Streamlit Community Cloud adds buttons to the header, which lies over the app's top bar."""
    css = theme.BASE_CSS + theme.LOGIN_CSS
    hosted = '.stApp:has([data-testid="stToolbarActionButton"], [data-testid="stMainMenu"])'
    for moved in ('[data-testid="stLayoutWrapper"]:has(> .st-key-topbar)', '[data-testid="stMainBlockContainer"]'):
        assert re.search(re.escape(f"{hosted} {moved}") + r" \{ padding-top: \d+px; \}", css)
    assert re.search(r'stHeader"\], body \[data-testid="stToolbar"\] \{ pointer-events: none; \}', css)
    # The toolbar itself must never be hidden
    for rule in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if re.search(r"display: none|visibility: hidden", rule[1]):
            assert not re.search(r'"(stHeader|stToolbar|stToolbarActions|stToolbarActionButton|stMainMenu)"', rule[0])


def test_sidebar_button_has_its_own_space():
    """The close button is 36px wide, 10px from the edge; the name must end before it."""
    css = theme.BASE_CSS
    header = re.search(r'stSidebarHeader"\] \{ position: absolute;([^}]*)\}', css)[1]
    assert "right: 10px" in header and "width: 36px" in header
    brand_margin = re.search(r"\.dn-brand \{[^}]*margin: 0 (\d+)px", css)[1]
    sidebar_padding = re.search(r'stSidebarUserContent"\] \{[^}]*padding: 22px (\d+)px', css)[1]
    assert int(brand_margin) + int(sidebar_padding) >= 10 + 36
    assert re.search(r'stSidebarCollapseButton"\] \{[^}]*visibility: visible', css)
