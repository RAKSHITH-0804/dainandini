# Dainandini

A journaling app where you write, speak or share a photo, talk it through with Gemini, and see your moods and themes over time. Built with Streamlit, Gemini, Firestore and Google sign-in.

Dainandini is for personal insight. It is not medical or mental health advice, and it is not an emergency service.

## Features

- Sign in with Google and stay signed in for up to 30 days.
- Chat with Gemini using text, photos, audio files and recorded voice notes.
- Save a conversation with a title, and optionally a place, a date and a mood. Reopen it later to continue.
- Search your reflections, or browse them in a calendar with mood faces.
- See streaks, moods and themes, and get a digest of the past 7 days, in your own time zone.
- Use Perspective Shift to get a calmer view of a difficult thought.
- Delete one reflection or all of your data.
- Choose one of six themes, on a computer or a phone.

## Run it locally

You need Python 3.14, a Firebase project with Firestore and a service account key, a Gemini API key, and a Google OAuth client (type: web application).

1. Install the packages:

   ```powershell
   python -m venv venv
   .\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   ```

2. Copy `.env.example` to `.env` and fill it in.

3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in. For `cookie_secret`, use a long random value:

   ```powershell
   .\venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

4. In the Google Cloud Console, add `http://localhost:8501/oauth2callback` to the OAuth client's authorized redirect URIs.

5. Start the app and open `http://localhost:8501` (not `127.0.0.1`):

   ```powershell
   .\venv\Scripts\python.exe -m streamlit run main.py
   ```

Git ignores `.env`, `secrets.toml` and the service account key. Never commit them.

Run the tests with `.\venv\Scripts\python.exe -m pytest tests`. They use fakes, so they never contact Gemini or Firestore.

## Public demo

Set `DEMO_MODE` to `true` to run a read-only demo with made-up entries:

```powershell
$env:DEMO_MODE = "true"; .\venv\Scripts\python.exe -m streamlit run main.py
```

It needs no login, Firestore, Gemini or other setting, and ignores them if they exist. Visitors can look at entries, insights, the calendar and sample searches, and change the theme. They can't write, upload, save or delete. Replies are written by hand and labelled "Sample". The content is in `demo.py`.

To turn it off again in the same window, run `Remove-Item Env:DEMO_MODE`.

### Streamlit Community Cloud

Deploy branch `launch-prep` with main file `main.py` and Python 3.14. In **Advanced settings → Secrets**, enter only:

```toml
DEMO_MODE = true
```

Never put real keys there for the demo. For the full app, use Cloud Run as described in [DEPLOY.md](DEPLOY.md).

## Settings

| Where | Name | Purpose |
| --- | --- | --- |
| `.env` or environment | `GEMINI_API_KEY` | Gemini key. Secret Manager is tried first if `GCP_PROJECT_ID` is set. |
| `.env` or environment | `GCP_PROJECT_ID` | Project that holds the `GEMINI_API_KEY` secret. |
| `.env` | `FIREBASE_APPLICATION_CREDENTIALS` | Path to the service account key, for local use only. |
| `.env` | `APP_ENV=development` | Optional. Shows a sandbox login without Google. Ignored on Cloud Run. |
| `.env`, environment or `secrets.toml` | `DEMO_MODE` | `true` runs the public read-only demo. Off by default. |
| `secrets.toml` | `[auth]` | Google sign-in settings. |
| `.streamlit/config.toml` | `maxUploadSize` | Upload limit per file, in MB. |

## Code

| File | Purpose |
| --- | --- |
| `main.py` | Starts the app and reports cancelled or failed sign-ins. |
| `app.py` | Loads the page and picks the screen. |
| `shell.py`, `dialogs.py` | Sidebar and top bar; save, search, settings and delete dialogs. |
| `journal.py`, `calendar_page.py`, `insights.py`, `perspective.py` | One screen each. |
| `conversation.py` | The open conversation: messages, attachments, replies and saving. |
| `entries.py`, `entry_list.py`, `analytics.py` | Reading, searching, listing and counting saved entries. |
| `auth.py` | Login page, sign-in and sign-out. |
| `gemini_service.py` | Prompts, crisis instructions, Gemini calls, retries and the fallback model. |
| `demo.py` | Made-up entries and sample replies for the public demo. |
| `firestore_service.py` | Saves, loads, updates and deletes reflections. |
| `theme.py`, `brand.py` | Theme colours, all CSS, logo and mood faces. Images are in `assets/`. |
| `time_utils.py`, `ui_safety.py` | Time zones and HTML escaping. |
| `config.py` | Reads settings and the Gemini key. |

## Privacy and security

- Text, photos and voice notes are sent to the Gemini API. Conversation text, moods, places and insights are saved in Firestore; photos and voice notes are not.
- Each reflection is stored at `users/{Google user ID}/journals/{entry ID}`. The server code in `firestore_service.py` keeps users apart. It uses the Firebase Admin SDK, which **bypasses** Firestore security rules.
- `firestore.rules` only restricts direct access from Firebase web and mobile clients. Deploy it anyway.
- Entries are not end-to-end encrypted. Administrators of the Google Cloud project can read them.
- Error details go to the server log. Users see a short message.

## Saved fields

Older entries may lack the newer fields, and the app handles that.

- `mood` (1 to 5) is the user's own choice. Without it, `mood_score` from Gemini (1 to 10) is halved and rounded up.
- `entry_date` (`YYYY-MM-DD`) is the day the entry is about. Without it, the day it was saved is used.
- `place` is what the user typed. `location_tag` is Gemini's guess.

## Known limits

- Replies come from `gemini-3.5-flash-lite`, or from `gemini-3.6-flash` if that fails. Each gets one attempt: about 15 seconds for text, 60 with files.
- Files can be up to 20MB each, with at most 10 photos, 10 voice notes and 60MB in total per message.
- An unsaved conversation is lost when the page is refreshed or the connection to the server is reset.
- If Gemini is unavailable, a reflection is saved without AI insights. Save it again later to add them.
- Photos and voice notes show in the conversation only until you leave it.
- Crisis guidance depends on Gemini following its instructions. It is not a guaranteed safety check.
- If the browser doesn't report a time zone, `Asia/Kolkata` is used.

## Deploy

See [DEPLOY.md](DEPLOY.md) for the Cloud Run steps.
