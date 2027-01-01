"""Settings and the Gemini key, read from the environment or Secret Manager."""
import logging
import os

import streamlit as st
from dotenv import load_dotenv
from google.auth.exceptions import DefaultCredentialsError
from google.cloud import secretmanager

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)



def is_demo_mode():
    """True if DEMO_MODE is on, in the environment or at the top of the Streamlit secrets."""
    value = os.environ.get("DEMO_MODE")
    if value is None:
        try:
            value = st.secrets.get("DEMO_MODE", "")
        except Exception:  # no secrets.toml
            value = ""
    return str(value).strip().lower() in ("1", "true", "yes", "on")


DEMO_MODE = is_demo_mode()  # public, read-only demo without any Google service
PROJECT_ID = os.environ.get("GCP_PROJECT_ID")
FIREBASE_KEY_PATH = os.environ.get("FIREBASE_APPLICATION_CREDENTIALS")  # local development only
IS_PRODUCTION = "K_SERVICE" in os.environ  # set by Cloud Run


def get_secret(project_id, secret_id):
    """Read the latest version of a secret, or None if it isn't available."""
    if not project_id:
        logger.info("GCP_PROJECT_ID is not set. Skipping Secret Manager.")
        return None
    try:
        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
        response = client.access_secret_version(request={"name": name})
        return response.payload.data.decode("UTF-8").strip()
    except DefaultCredentialsError:
        logger.warning("No Google Application Default Credentials. Skipping Secret Manager.")
    except Exception as e:
        logger.warning(f"Could not read secret '{secret_id}' from Secret Manager: {e}")
    return None


def get_gemini_api_key():
    """Try Secret Manager, then the environment (.env), then Streamlit secrets."""
    api_key = get_secret(PROJECT_ID, "GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if api_key:
        return api_key
    try:
        return st.secrets.get("GEMINI_API_KEY")
    except Exception:  # no secrets.toml
        return None


GEMINI_API_KEY = None if DEMO_MODE else get_gemini_api_key()
