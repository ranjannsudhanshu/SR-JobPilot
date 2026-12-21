# SR JobPilot Production Deployment Checklist

This project is not production-ready until the checks below are completed in the hosting accounts.

## 1. Render API service

1. Create/sync the Blueprint from `render.yaml`.
2. Set `APP_ENV=production`.
3. Set `DATABASE_URL` to the managed PostgreSQL **external or internal connection string appropriate to the service network**. Verify the database is PostgreSQL, not the development SQLite fallback.
4. Set `JWT_SECRET` to a unique random value of at least 32 characters. Do not reuse the CI value.
5. Set `CORS_ORIGINS` to the exact HTTPS frontend origin(s), comma-separated. Never use `*`.
6. Set `FRONTEND_URL` to the canonical HTTPS frontend URL.
7. Configure `ADMIN_EMAILS` with the intended administrator email addresses.
8. Configure `REDIS_URL` with a private Redis-compatible Render Key Value connection URL if shared rate limiting is required.
9. Configure Gmail and SMTP values only after OAuth consent and email provider setup is complete.

## 2. Resume file persistence (API service only)

Render's service filesystem is ephemeral unless a persistent disk is attached. Resume files are handled by the API; the background worker does not need the upload disk.

1. In the **API service** dashboard, attach a persistent disk at `/var/data`.
2. Choose a disk size and paid service plan after reviewing Render pricing. Persistent disks are not available on Free instances and are billed.
3. Set `RESUME_UPLOAD_DIR=/var/data/resumes`.
4. Only after the disk is attached and the service has redeployed, set `RESUME_STORAGE_PERSISTENT=true`.
5. Verify `GET /api/health/ready` reports `resume_storage.ok=true`, `writable=true`, and `mode=persistent_volume`.
6. Upload a test resume, redeploy the API, and verify that the same user's resume remains downloadable.

The application's read/write probe confirms that the configured directory is currently writable/readable; it cannot independently prove that the path is backed by a persistent disk. The operator must attach and verify the disk.

Do not attach the API disk to the worker: Render disks are service-specific and cannot be shared.

## 3. Background worker

Deploy the `sr-jobpilot-worker` service from the Blueprint. Set the same production `DATABASE_URL` and `JWT_SECRET` as the API. If Gmail monitoring/digests are enabled, also set the same Gmail OAuth client ID, client secret, and token encryption key. Configure job board environment variables as needed.

Confirm worker startup logs show the scheduler started and monitor logs for repeated provider, Gmail, or database failures.

## 4. Gmail OAuth

1. In Google Cloud Console, enable the Gmail API.
2. Configure the OAuth consent screen and publish/verify the app as required for the intended users.
3. Add the exact callback URL `https://YOUR_API_HOST/api/automation/gmail/callback` to authorized redirect URIs.
4. Set `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, and `GMAIL_REDIRECT_URI` on API and worker.
5. Generate a valid Fernet key for `GMAIL_TOKEN_ENCRYPTION_KEY`; use the same key on API and worker. Keep it secret and stable or stored tokens will become unreadable.
6. Test connect, status, job scan, HR scan, explicit send, reply, and disconnect using a dedicated test mailbox. Do not use a personal production mailbox for initial testing.
7. The OAuth scopes include Gmail read and send. Obtain the appropriate Google verification before public rollout.

## 5. SMTP and AI

- Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL` using a verified sender/domain. Test verification and password-reset delivery.
- Configure `AI_API_KEY`, `AI_BASE_URL`, and `AI_MODEL` only if AI-powered assistance is intended. Never commit credentials.

## 6. Release gates

- Latest GitHub Actions backend tests and frontend build are green.
- `/api/health/ready` returns healthy in production.
- Confirm registration, email verification, login, password reset, profile isolation, resume upload/download, account export/deletion, job discovery, and rate limiting.
- Verify user A cannot access user B's resumes, applications, email messages, or profile data.
- Perform a backup/restore drill for PostgreSQL and a resume-disk persistence test.
- Review privacy policy, terms, support contact, monitoring, incident response, and applicable legal requirements before public launch.

Never paste secrets into GitHub issues, commits, chat messages, or client-side environment variables.
