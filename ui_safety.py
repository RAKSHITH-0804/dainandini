"""Helpers that make user- and AI-written text safe to place inside HTML.

Use these for every dynamic value shown with `unsafe_allow_html=True`.
"""
import html
from urllib.parse import urlsplit


def safe_text(value) -> str:
    """Escape a short, single-line value (name, email, mood...)."""
    if value is None:
        return ""
    return html.escape(" ".join(str(value).split()), quote=True)


def safe_multiline(value) -> str:
    """Escape longer text and keep its line breaks.

    Newlines become <br>, because a blank line would make Markdown leave the
    surrounding HTML block.
    """
    if value is None:
        return ""
    lines = str(value).strip().splitlines()
    return "<br>".join(html.escape(line.strip(), quote=True) for line in lines)


def safe_image_url(value) -> str:
    """Return an escaped https image URL, or "" when it is not a valid one."""
    url = str(value or "").strip()
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    if parts.scheme != "https" or not parts.netloc:
        return ""
    return html.escape(url, quote=True)
