# Dainandini

[![Tests](https://github.com/RAKSHITH-0804/dainandini/actions/workflows/tests.yml/badge.svg)](https://github.com/RAKSHITH-0804/dainandini/actions/workflows/tests.yml)

**[Try the live demo](https://dainandini.streamlit.app)**. It's read-only, with made-up entries and no sign-in.

**[Watch the full demo video](https://drive.google.com/file/d/1F9td4-SJOejV2-pzA1WPLZquho7XF2OW/view)** (2½ minutes). It shows the full app with live Gemini replies.

Dainandini is an AI journal. Write, speak or share a photo, talk your day through with Gemini, and save the conversation as a reflection. Over time it shows your moods, themes and streaks.

It is for reflection only. It is not medical advice and not an emergency service.

## Screenshots

These show the demo, so every entry is made up.

![A saved conversation with sample replies](docs/conversation.webp)

| Insights | Calendar |
| --- | --- |
| ![Insights page with streaks, a mood chart and recurring themes](docs/insights.webp) | ![Calendar with mood faces on days that have entries](docs/calendar.webp) |

<img src="docs/phone-midnight.webp" alt="New reflection on a phone in the Midnight theme" width="260">

## What it does

- **Journal:** chat with Gemini using text, photos, audio files or recorded voice notes.
- **Save:** keep a conversation with a title and date, and optionally a place and mood. Reopen it later to continue.
- **Look back:** search your reflections, or browse a calendar with mood faces.
- **Insights:** see streaks, a 7-day mood chart and recurring themes, and generate a weekly digest.
- **Perspective Shift:** get a calmer view of a difficult thought.
- **Your data:** delete one reflection, or everything.
- **Design:** six themes, for computers and phones.

Built with Python, Streamlit, Gemini, Firestore and Google sign-in.

## Run the demo locally

You only need Python 3.14. These are PowerShell commands:

```powershell
git clone https://github.com/RAKSHITH-0804/dainandini.git
cd dainandini
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:DEMO_MODE = "true"
.\venv\Scripts\python.exe -m streamlit run main.py
```

The demo ignores all keys and never contacts Google, Gemini or Firestore. Visitors can't write, upload, save or delete. Replies are written by hand and labelled "Sample"; they are in `dainandini/demo/content.py`.

To leave demo mode, run `Remove-Item Env:DEMO_MODE`.

## Run the full app locally

You also need a Firebase project with Firestore and a service account key, a Gemini API key, and a Google OAuth client (type: web application).

1. Install the app as above, without setting `DEMO_MODE`.
2. Copy `.env.example` to `.env` and fill it in.
3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in. For `cookie_secret`, use a long random value:

   ```powershell
   .\venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

4. In the Google Cloud Console, add `http://localhost:8501/oauth2callback` to the OAuth client's authorized redirect URIs.
5. Start the app, then open `http://localhost:8501` (not `127.0.0.1`):

   ```powershell
   .\venv\Scripts\python.exe -m streamlit run main.py
   ```

Git ignores `.env`, `secrets.toml` and the service account key. Never commit them.

## Settings

| Where | Name | Purpose |
| --- | --- | --- |
| `.env` or environment | `GEMINI_API_KEY` | Gemini key. Secret Manager is tried first if `GCP_PROJECT_ID` is set. |
| `.env` or environment | `GCP_PROJECT_ID` | Project that holds the `GEMINI_API_KEY` secret. |
| `.env` | `FIREBASE_APPLICATION_CREDENTIALS` | Path to the service account key, for local use only. |
| `.env` | `APP_ENV=development` | Optional. Adds a local login without Google. Ignored on Cloud Run. |
| `.env`, environment or `secrets.toml` | `DEMO_MODE` | `true` runs the read-only demo. Off by default. |
| `secrets.toml` | `[auth]` | Google sign-in settings. |
| `.streamlit/config.toml` | `maxUploadSize` | Upload limit per file, in MB. |

## Tests

```powershell
.\venv\Scripts\python.exe -m pytest tests
```

The tests use fakes, so they never contact Gemini or Firestore. GitHub runs them on every push to `master` and on pull requests.

## Deploy

- **Demo, on Streamlit Community Cloud:** the live demo runs from branch `master` with main file `main.py` and Python 3.14. Its only secret is `DEMO_MODE = true`. Never put real keys there.
- **Full app, on Google Cloud Run:** follow [DEPLOY.md](DEPLOY.md). **The Cloud Run steps and the Docker build have not been tested for this version.**

## Architecture

`main.py` starts the server and runs `dainandini/app.py`, which picks the screen. The code is in layers, and each one only uses the layers below it (a test checks this):

```text
main.py                 starts the app, reports cancelled or failed sign-ins
dainandini/
  app.py                page setup; picks the screen
  ui/                   everything drawn on screen
    screens/            login, journal, calendar, Insights, Perspective Shift
  demo/                 made-up entries for the public demo
  services/             Gemini, Firestore, sign-in, the open conversation
  core/                 settings, saved-entry logic, small helpers
assets/  docs/  tests/
```

A message goes from `ui/screens/journal.py` to `services/conversation.py`, which asks `gemini_service.py` for a reply. Saving goes through `conversation.py` to `firestore_service.py`. In demo mode, entries come from `demo/content.py` instead.

| File in `dainandini/` | Purpose |
| --- | --- |
| `ui/shell.py`, `ui/dialogs.py` | Sidebar and top bar; save, search, settings and delete dialogs. |
| `ui/theme.py` | Theme colours and all CSS. |
| `ui/entry_list.py`, `ui/helplines.py` | Lists of saved entries; the crisis helplines shown on screen. |
| `ui/screens/login.py` | Login page, privacy note and sign-out. |
| `ui/screens/journal.py`, `calendar_page.py`, `insights.py`, `perspective.py` | One screen each. |
| `demo/content.py` | Made-up entries and sample replies. |
| `services/auth.py` | Google sign-in and the signed-in user. |
| `services/conversation.py` | The open conversation: messages, attachments, replies and saving. |
| `services/gemini_service.py` | Gemini calls, time limits and the fallback model. |
| `services/prompts.py` | Everything Gemini is told, including the crisis instructions. |
| `services/firestore_service.py` | Saves, loads, updates and deletes reflections. |
| `core/config.py` | Reads settings and the Gemini key. |
| `core/entries.py`, `core/analytics.py` | Reading, searching and counting saved entries. |
| `core/brand.py` | Name, logo and mood faces. Images are in `assets/`. |
| `core/time_utils.py`, `core/ui_safety.py` | Time zones and HTML escaping. |

### Saved fields

Each reflection is stored at `users/{Google user ID}/journals/{entry ID}`. Older ones may lack the newer fields, and the app handles that.

- `mood` (1 to 5) is the user's own choice. Without it, `mood_score` from Gemini (1 to 10) is halved and rounded up.
- `entry_date` (`YYYY-MM-DD`) is the day the reflection is about. Without it, the day it was saved is used.
- `place` is what the user typed. `location_tag` is Gemini's guess.

## Privacy and security

- Text, photos and voice notes are sent to the Gemini API. Conversations, moods, places and insights are saved in Firestore; photos and voice notes are not.
- The server code in `dainandini/services/firestore_service.py` keeps users apart. It uses the Firebase Admin SDK, which **bypasses** Firestore security rules. `firestore.rules` only restricts direct access from Firebase web and mobile clients; deploy it anyway.
- Reflections are not end-to-end encrypted. Administrators of the Google Cloud project can read them.
- Error details go to the server log. Users see a short message.

## Known limits

- Replies come from `gemini-3.5-flash-lite`, or from `gemini-3.6-flash` if that fails. Each gets one attempt: about 15 seconds for text, 60 with files.
- Files can be up to 20MB each, with at most 10 photos, 10 voice notes and 60MB in total per message.
- An unsaved conversation is lost when the page is refreshed or the connection to the server is reset.
- If Gemini is unavailable, a reflection is saved without AI insights. Save it again later to add them.
- Photos and voice notes show in the conversation only until you leave it.
- The writing screens always show crisis helplines for India and the US, and the full list appears when Gemini can't reply. The app doesn't detect a crisis by itself: advice inside a reply still depends on Gemini following its instructions.
- If the browser doesn't report a time zone, `Asia/Kolkata` is used.

## How this was built

Built by Rakshith with AI assistance. I shaped the idea, chose the name, created the HTML designs, made the product decisions, tested the app and deployed it.

## Earlier name

The app used to be called ReflectPulse. Some Google Cloud names still use `reflectpulse`, because renaming them would break running services.
