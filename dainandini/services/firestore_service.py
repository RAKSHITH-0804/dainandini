"""Journal storage in Firestore, under users/{user_id}/journals/{entry_id}.

The Admin SDK bypasses Firestore security rules, so this module is what keeps
users apart: every path is built from the signed-in user's ID.
"""
import logging
import os
from datetime import datetime, timezone

import firebase_admin
from firebase_admin import credentials, firestore

from dainandini.core.config import DEMO_MODE, FIREBASE_KEY_PATH

logger = logging.getLogger(__name__)


def initialize_firebase():
    """Return a Firestore client, or None if it can't be created.

    Uses the service account file if one is configured, and otherwise
    Application Default Credentials.
    """
    try:
        if not firebase_admin._apps:
            if FIREBASE_KEY_PATH and os.path.exists(FIREBASE_KEY_PATH):
                firebase_admin.initialize_app(credentials.Certificate(FIREBASE_KEY_PATH))
            else:
                firebase_admin.initialize_app()
        return firestore.client()
    except Exception as e:
        logger.error(f"Could not connect to Firestore: {e}. Locally, set FIREBASE_APPLICATION_CREDENTIALS.")
        return None


db = None if DEMO_MODE else initialize_firebase()  # without it, every function here refuses to run


def _journals(user_id: str):
    """The journal collection of one user. Refuses an empty user ID."""
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A user ID is required.")
    if not db:
        raise ConnectionError("Firestore client is not initialized.")
    return db.collection("users").document(user_id).collection("journals")


def _owned_entry(user_id: str, entry_id: str):
    """Reference to an entry, or None if it no longer exists. Refuses other users' entries."""
    if not entry_id:
        raise ValueError("An entry ID is required.")
    doc_ref = _journals(user_id).document(entry_id)
    doc = doc_ref.get()
    if not doc.exists:
        logger.warning(f"Journal entry {entry_id} not found.")
        return None
    if doc.to_dict().get("user_id") != user_id:
        raise PermissionError("This entry belongs to another user.")
    return doc_ref


def create_journal_entry(user_id: str, entry_data: dict) -> str:
    """Save a new entry and return its ID."""
    now = datetime.now(timezone.utc)
    doc_ref = _journals(user_id).document()
    doc_ref.set({"created_at": now, **entry_data, "user_id": user_id, "updated_at": now})
    return doc_ref.id


def get_journal_entries(user_id: str) -> list:
    """All entries of one user, newest first."""
    docs = _journals(user_id).order_by("created_at", direction=firestore.Query.DESCENDING).get()
    return [{**doc.to_dict(), "id": doc.id} for doc in docs]


def update_journal_entry(user_id: str, entry_id: str, update_data: dict) -> bool:
    """Update an entry. Returns False if it no longer exists; other problems raise."""
    doc_ref = _owned_entry(user_id, entry_id)
    if doc_ref is None:
        return False
    doc_ref.update({**update_data, "updated_at": datetime.now(timezone.utc)})
    return True


def delete_journal_entry(user_id: str, entry_id: str) -> bool:
    """Delete an entry. Returns False if it no longer exists; other problems raise."""
    doc_ref = _owned_entry(user_id, entry_id)
    if doc_ref is None:
        return False
    doc_ref.delete()
    return True


def delete_all_entries(user_id: str) -> int:
    """Permanently delete every entry of one user and return how many."""
    journals = _journals(user_id)
    deleted = 0
    while docs := journals.limit(400).get():  # a batch can hold up to 500 writes
        batch = db.batch()
        for doc in docs:
            batch.delete(doc.reference)
        batch.commit()
        deleted += len(docs)
    return deleted
