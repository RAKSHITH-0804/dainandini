"""Both themes: same tokens, one CSS injection, readable text, working charts."""
import re
from zoneinfo import ZoneInfo

import pytest

import analytics
import theme
from conftest import ENTRY


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(a, b):
    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_theme_list():
    assert theme.THEME_NAMES == ["🍂 Warm Charcoal", "🔥 Obsidian Flame"]
    assert theme.DEFAULT_THEME == theme.THEME_NAMES[0]
    warm, flame = theme.THEMES.values()
    assert warm.keys() == flame.keys()


def test_css_only_uses_defined_variables():
    # Browsers silently drop the whole style tag if the CSS contains "<"
    assert "<" not in theme.FONTS + theme.BASE_CSS + theme.LOGIN_CSS
    used = set(re.findall(r"var\(--rp-([a-z-]+)\)", theme.BASE_CSS + theme.LOGIN_CSS))
    assert used <= theme.THEMES[theme.DEFAULT_THEME].keys()


@pytest.mark.parametrize("name", theme.THEME_NAMES)
def test_text_is_readable(name):
    colors = theme.THEMES[name]
    for surface in ("surface", "surface-raised", "surface-high"):
        for text in ("text", "text-muted", "primary"):
            assert contrast(colors[text], colors[surface]) >= 4.5, (text, surface)
    for stop in re.findall(r"#\w{6}", colors["primary-gradient"]) + [colors["primary"]]:
        assert contrast(colors["on-primary"], stop) >= 4.5, stop


@pytest.mark.parametrize("name", theme.THEME_NAMES)
@pytest.mark.parametrize("entries", [[], [ENTRY]])
def test_charts_render(name, entries):
    for fig in (analytics.generate_mood_trend_chart(entries, ZoneInfo("Asia/Kolkata"), name),
                analytics.generate_theme_distribution_chart(entries, name)):
        assert fig.layout.paper_bgcolor == theme.THEMES[name]["surface-raised"]
        fig.to_json()


def test_switching_theme_sticks_and_css_is_injected_once(app):
    app.at.run()
    app.at.selectbox(key="theme_picker").select(theme.OBSIDIAN_FLAME).run()
    for _ in range(2):
        styles = [h for h in app.at.get("html") if "<style>" in h.proto.body]
        assert len(styles) == 1 and "#050404" in styles[0].proto.body
        app.at.run()
    assert app.at.session_state["theme"] == theme.OBSIDIAN_FLAME
