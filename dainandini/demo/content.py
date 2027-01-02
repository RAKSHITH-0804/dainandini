"""Made-up content for the public demo (`DEMO_MODE`).

Everything here is fiction written for the demo, including the AI replies. Nothing
is read from or sent to Google, Gemini or Firestore.
"""
from datetime import date, timedelta
from typing import Any, Dict, List

import streamlit as st

USER = {"id": "demo", "name": "Rakshith", "email": "Made-up entries for the demo"}
BANNER = "Demo: made-up entries and sample replies. You can look around, but not write or save."
NOTE = "Read-only demo. Not medical advice."
SAMPLE = '<span class="dn-sample">Sample</span>'

WHY_TITLE = "Why this is a demo"
WHY = """
Dainandini is a private journal, so this public link uses made-up entries and sample replies. Running it openly \
would need paid hosting and AI usage, and stronger privacy safeguards for real users' data. The full app has \
Google sign-in, Firestore storage and live Gemini replies. I can show it in a live walkthrough.
"""
VIDEO = "https://drive.google.com/file/d/1F9td4-SJOejV2-pzA1WPLZquho7XF2OW/view"
GITHUB = "https://github.com/RAKSHITH-0804/dainandini"
LINKEDIN = "https://www.linkedin.com/in/rakshith-on"

ABOUT = """
This is a read-only demo.

- The entries, moods and insights are made up.
- Replies marked **Sample** were written for the demo. They don't come from an AI model.
- There is no sign-in, and you can't write, upload, save or delete anything.
- Your theme choice is remembered in a cookie in this browser.

Dainandini is for reflection only. It is not medical advice.
"""

# Days ago, title, place, mood, themes, then the conversation: user, reply, user, reply...
_ENTRIES = [
    (0, "Rain on the terrace", "Home", 4, ["Nature", "Rest"], [
        "It rained all afternoon. I took my tea to the terrace door and just watched it for a while.",
        "That sounds like a quiet pause in the day. What did you notice while you were watching?",
        "How the whole street slowed down. Nobody was in a hurry, and for once I wasn't either.",
        "It seems the rain gave you permission to slow down too. Where else could you find ten minutes like that this week?",
    ]),
    (1, "Finished the report", "Office", 3, ["Work", "Progress"], [
        "I finally sent the report. I thought I'd feel proud, but mostly I feel tired.",
        "Tired makes sense after a long push. What was the hardest part to finish?",
        "The last section. I rewrote it four times before I let it go.",
        "Letting it go took something too. What would a small reward for that look like?",
    ]),
    (2, "Long call with Amma", "Home", 5, ["Family", "Gratitude"], [
        "Amma taught me her lemon rice recipe over video. She laughed at how I cut the chillies.",
        "What a warm picture. What made her laugh the most?",
        "I was so careful, like it was surgery. I'm grateful we still have these calls.",
        "Those calls clearly matter to you both. What would you like to cook with her next?",
    ]),
    (3, "A difficult meeting", "Office", 2, ["Work", "Stress"], [
        "My idea was dismissed in two minutes today. I kept replaying it on the bus home.",
        "That stings, especially when you'd put thought into it. Which part keeps coming back?",
        "That I didn't explain it well. I went quiet instead.",
        "Going quiet is a very human reaction. If you had one more minute in that room, what would you say?",
    ]),
    (5, "Morning walk by the lake", "Kukkarahalli Lake", 4, ["Nature", "Health"], [
        "I walked around the lake before work. Counted eleven pelicans.",
        "Eleven! What is it like to start the day outdoors?",
        "My head is clearer. I want to do it twice a week.",
        "Twice a week sounds kind and realistic. Which days would be easiest to protect?",
    ]),
    (8, "Old friends, filter coffee", "Mysuru", 5, ["Friends", "Gratitude"], [
        "Met Ravi and Meera after three years. We talked until the café closed.",
        "Three years, and you still closed the place down. What felt the same as before?",
        "The jokes. And nobody had to pretend that everything was going well.",
        "Friends you don't have to pretend with are rare. How could you keep this from taking three more years?",
    ]),
    (11, "Couldn't sleep", "Home", 2, ["Stress", "Health"], [
        "Awake until 2 again, thinking about money and everything I haven't done.",
        "Nights can make every worry louder. Which one was the loudest?",
        "The loan. In daylight I know there is a plan for it.",
        "You have a plan, even if 2 a.m. forgets it. Would writing it on paper by the bed help?",
    ]),
    (15, "First guitar lesson", "Music school", 4, ["Learning", "Joy"], [
        "My fingers hurt and I can play exactly one chord. I loved it.",
        "One chord is where every song starts. What did you love about it?",
        "Being a beginner. Nobody expected me to be good.",
        "There's freedom in that. Where else might you enjoy being a beginner?",
    ]),
    (20, "Cleaned the balcony", "Home", 3, ["Home", "Progress"], [
        "I finally cleared the balcony. Found two pots that are somehow still alive.",
        "Survivors! What will you do with the space now?",
        "Put a chair there. Maybe grow tulsi again.",
        "A chair and some tulsi sounds like a good corner. When could you sit there first?",
    ]),
    (27, "Train to Hampi", "Hampi", 5, ["Travel", "Nature"], [
        "Took the early train with no plan. Climbed a hill and saw the sunrise over the boulders.",
        "No plan and a sunrise. What did it feel like up there?",
        "Small, in a good way. My problems looked small too.",
        "That's a view worth keeping. What would you like to remember from that hill on an ordinary Tuesday?",
    ]),
]

SAMPLE_SEARCHES = ["Coffee", "Office", "Amma", "Hampi"]

# The suggestion chips open an entry here, because visitors can't write
SUGGESTED_DAYS = [0, 2, 3]

THOUGHT = "Everyone else my age seems to be further ahead than I am."
PERSPECTIVE = (
    "It can hurt to measure your whole life against the parts of other people's lives that you can see. "
    "You are also carrying things they can't see. What is one thing you can do now that was hard for you a year ago?"
)
DIGEST = """
### Mood
The week moved from a hard meeting to a slow, rainy afternoon at home. The brightest day was the call with Amma.

### Themes
Work took a lot of energy, and quiet moments outdoors or at a window gave some of it back.

### A question for next week
Which ten-minute pause would you like to protect?
"""


def entries(today: date) -> List[Dict[str, Any]]:
    """The made-up entries, newest first. Dates follow today, so the demo never looks old."""
    made = []
    for days_ago, title, place, mood, themes, lines in _ENTRIES:
        made.append({
            "id": f"demo{days_ago}", "title": title, "place": place, "mood": mood, "theme_tags": themes,
            "entry_date": (today - timedelta(days=days_ago)).isoformat(),
            "chat_transcript": [{"role": "model" if i % 2 else "user", "content": line} for i, line in enumerate(lines)],
        })
    return made


def entry_for_chip(index: int, today: date) -> Dict[str, Any]:
    return next(e for e in entries(today) if e["id"] == f"demo{SUGGESTED_DAYS[index]}")


def banner():
    """Shown on top of every screen except a conversation, which has `note()` at the bottom."""
    st.markdown(f'<div class="dn-demo" role="note">{BANNER}</div>', unsafe_allow_html=True)


def note():
    st.markdown(f'<div class="dn-demo-note" role="note">{NOTE}</div>', unsafe_allow_html=True)
