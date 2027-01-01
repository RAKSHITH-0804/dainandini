"""Shared fakes: tests never touch real Gemini, Firestore or secrets."""
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ["DEMO_MODE"] = "false"  # whatever a local .env says

# Keep module imports away from real Google services
with patch("google.cloud.secretmanager.SecretManagerServiceClient", side_effect=RuntimeError("offline")), \
     patch("firebase_admin.initialize_app"), \
     patch("firebase_admin.firestore.client", return_value=MagicMock()):
    from dainandini.services import auth  # noqa: F401 - loads config
    from dainandini.services import firestore_service
    from dainandini.services import gemini_service as gs
    from dainandini.ui import theme

from streamlit.testing.v1 import AppTest

gs.client = None  # a real key may be configured locally; tests must never use it

XSS = "<img src=x onerror=alert(1)>"

ENTRY = {
    "id": "e1", "title": "T", "mood_category": XSS, "mood_score": 5, "summary": "s",
    "theme_tags": ["Work"], "has_audio": True, "created_at": datetime.now(timezone.utc),
    "chat_transcript": [{"role": "model", "content": "hi"}, {"role": "user", "content": "yo"}],
}


@pytest.fixture
def app():
    entries = [dict(ENTRY)]
    chat = MagicMock()
    chat.send_message.return_value = SimpleNamespace(text="AI reply")
    with patch.object(firestore_service, "get_journal_entries", return_value=entries), \
         patch.object(theme, "sync_browser"), \
         patch.object(firestore_service, "create_journal_entry", return_value="new1") as create, \
         patch.object(firestore_service, "update_journal_entry", return_value=True) as update, \
         patch.object(firestore_service, "delete_journal_entry", return_value=True) as delete, \
         patch.object(gs, "create_chat_session", return_value=chat) as create_chat:
        at = AppTest.from_file(str(ROOT / "dainandini" / "app.py"), default_timeout=30)
        at.session_state["authenticated"] = True
        at.session_state["user"] = {
            "id": "u1", "email": XSS, "name": XSS,
        }
        yield SimpleNamespace(at=at, entries=entries, chat=chat, create=create, update=update,
                              delete=delete, create_chat=create_chat)
