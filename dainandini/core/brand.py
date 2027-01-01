"""The Dainandini name, lotus logo and mood faces."""
import base64
from pathlib import Path

APP_NAME = "Dainandini"
ASSETS = Path(__file__).resolve().parents[2] / "assets"  # in the project root
LOGO_FILE = ASSETS / "logo.svg"
LANDSCAPE_FILE = ASSETS / "landscape.webp"

_LOGO = LOGO_FILE.read_text(encoding="utf-8").strip()


def logo_svg(color: str, petal: str) -> str:
    """The lotus in the given colours."""
    return _LOGO.replace("#304f78", color).replace("#d6ad75", petal)


def data_uri(svg: str) -> str:
    """An SVG as a CSS-safe data URI."""
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def image_uri(name: str) -> str:
    """A PNG from assets/ as a data URI."""
    return "data:image/png;base64," + base64.b64encode((ASSETS / name).read_bytes()).decode()


# Moods are stored as 1 (Awful) to 5 (Great)
MOODS = {1: "Awful", 2: "Low", 3: "Okay", 4: "Good", 5: "Great"}
_FACES = {
    1: ("#ef9990", "M12 13v2M24 13v2", "M11 25Q18 16 25 25"),
    2: ("#f6b479", "M12 13v2M24 13v2", "M12 24Q18 19 24 24"),
    3: ("#f7d875", "M12 13v2M24 13v2", "M13 22H23"),
    4: ("#b8d694", "M12 13v2M24 13v2", "M11 21Q18 29 25 21"),
    5: ("#82c8b0", "M9 15Q12 10 15 15M21 15Q24 10 27 15", "M10 20Q18 34 26 20Z"),
}


def face_svg(mood: int) -> str:
    """The drawn face for a mood from 1 to 5."""
    color, eyes, mouth = _FACES[mood]
    mouth_fill = "#403829" if mood == 5 else "none"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" role="img" aria-label="{MOODS[mood]}">'
        f'<circle cx="18" cy="18" r="17" fill="{color}"/>'
        f'<g stroke="#403829" stroke-width="1.9" stroke-linecap="round" fill="none">'
        f'<path d="{eyes}"/><path d="{mouth}" fill="{mouth_fill}"/></g></svg>'
    )
