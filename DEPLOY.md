# Deploy Dainandini to Cloud Run

> These steps and the Docker build have not been tested for this version.

The Cloud Run service, its service account and the `reflectpulse-secrets-toml` secret keep the old name `reflectpulse`. Renaming them would create new ones instead of updating yours.

Run these in PowerShell, in the project folder. Cloud Run, Cloud Build, Artifact Registry and Secret Manager can cost money, so set a budget alert first. An open browser tab keeps an instance running and billed.

You need the [gcloud CLI](https://cloud.google.com/sdk/docs/install) and a project with billing enabled.

## 1. Choose the project

Use **the same project as your Firestore data**: it is the `project_id` in your service account key file. On Cloud Run the app connects to Firestore in the project it runs in.

```powershell
$PROJECT_ID = "your-firebase-project-id"
$REGION = "asia-south1"
gcloud auth login
gcloud config set project $PROJECT_ID
$PROJECT_NUMBER = gcloud projects describe $PROJECT_ID --format="value(projectNumber)"
$URL = "https://reflectpulse-$PROJECT_NUMBER.$REGION.run.app"
$URL
```

Keep this window open; later steps use these variables.

```powershell
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com firestore.googleapis.com
```

## 2. Set up Google sign-in

In the Google Cloud Console, under **APIs & Services**:

1. Open your OAuth client and add `URL/oauth2callback` to **Authorized redirect URIs**, using the URL printed above. Keep the localhost one for development.
2. On the OAuth consent screen, set the publishing status to **In production**. While it is "Testing", only listed test users can sign in.

## 3. Create the secrets

Make a live copy of the sign-in settings **outside** the project folder:

```powershell
Copy-Item .streamlit\secrets.toml.example $HOME\dainandini-live.toml
notepad $HOME\dainandini-live.toml
```

Fill in the client ID and client secret. Set `redirect_uri` to `URL/oauth2callback`, exactly as in step 2. Use a **new** `cookie_secret`, not your local one. Then store it and delete the copy:

```powershell
gcloud secrets create reflectpulse-secrets-toml --data-file="$HOME\dainandini-live.toml"
Remove-Item $HOME\dainandini-live.toml
```

Copy your Gemini key to the clipboard, then run:

```powershell
Get-Clipboard | gcloud secrets create GEMINI_API_KEY --data-file=-
```

If a secret already exists, use `gcloud secrets versions add NAME --data-file=...` instead of `create`.

## 4. Create the service account

It can only use Firestore and read these two secrets.

```powershell
$SA = "reflectpulse-run@$PROJECT_ID.iam.gserviceaccount.com"
gcloud iam service-accounts create reflectpulse-run --display-name="Dainandini on Cloud Run"
gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:$SA" --role="roles/datastore.user" --condition=None
gcloud secrets add-iam-policy-binding GEMINI_API_KEY --member="serviceAccount:$SA" --role="roles/secretmanager.secretAccessor"
gcloud secrets add-iam-policy-binding reflectpulse-secrets-toml --member="serviceAccount:$SA" --role="roles/secretmanager.secretAccessor"
```

Let Cloud Build build the app. This takes a couple of minutes to apply:

```powershell
gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:$PROJECT_NUMBER-compute@developer.gserviceaccount.com" --role="roles/run.builder" --condition=None
```

## 5. Deploy the Firestore rules

Needs [Node.js](https://nodejs.org). This replaces the project's current Firestore rules, so check them first in the Firebase Console if another app uses the same project.

```powershell
npx firebase-tools login
npx firebase-tools deploy --only firestore:rules --project $PROJECT_ID
```

## 6. Deploy the app

Check that no secrets would be uploaded. `.env`, `secrets.toml` and key files must not be listed:

```powershell
gcloud meta list-files-for-upload
```

Then deploy:

```powershell
gcloud run deploy reflectpulse `
  --source . `
  --region $REGION `
  --service-account $SA `
  --allow-unauthenticated `
  --port 8080 `
  --memory 1Gi `
  --min-instances 0 `
  --max-instances 1 `
  --timeout 3600 `
  --session-affinity `
  --set-env-vars "GCP_PROJECT_ID=$PROJECT_ID" `
  --update-secrets "/secrets/secrets.toml=reflectpulse-secrets-toml:latest"
```

- `--allow-unauthenticated` makes the login page public. Journals still need Google sign-in.
- `--max-instances 1` limits cost and keeps each user's session and uploads on one instance. If you raise it, keep `--session-affinity`.
- `--timeout 3600` keeps the connection open for up to an hour, the longest Cloud Run allows.

## 7. Check the live app

1. Open the URL from step 1 and sign in. If Google shows `redirect_uri_mismatch`, compare the URI in steps 2 and 3 character by character.
2. Chat, attach a photo and a voice note, save, reopen, and delete a test reflection.
3. Cancel a sign-in and check that the login page says so.
4. If something fails, read the log:

```powershell
gcloud run services logs read reflectpulse --region $REGION --limit 50
```

## Update or roll back

To update, run the command in step 6 again. To go back to an earlier version:

```powershell
gcloud run revisions list --service reflectpulse --region $REGION
gcloud run services update-traffic reflectpulse --region $REGION --to-revisions REVISION_NAME=100
```

After changing a secret, deploy again so the app reads the new version.
