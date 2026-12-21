# SR JobPilot cloud worker deployment

The API and the background worker are separate processes. Deploying only the web API does **not** provide 24x7 automation.

## Create a Render Background Worker

Create a new **Background Worker** using this repository and the same branch as the API.

- Root Directory: `server`
- Build Command: `pip install -r requirements.txt`
- Start Command: `python -m app.worker`
- Runtime: Python 3

Configure the same persistent PostgreSQL `DATABASE_URL` used by the API. Also configure:

- `JWT_SECRET` — same signing secret as the API (the worker imports the shared application settings).
- `APP_ENV=production`
- `GMAIL_CLIENT_ID`
- `GMAIL_CLIENT_SECRET`
- `GMAIL_REDIRECT_URI`
- `GMAIL_TOKEN_ENCRYPTION_KEY`

Do not create a separate database for the worker. It must share the API database so per-user opt-ins, Gmail connections, job history and report data remain consistent.

## What this worker currently does

- Starts immediately and then checks eligible accounts every 15 minutes.
- Runs a separate public job-feed search for every career profile when a user has enabled background search and their configured interval has elapsed.
- Persists discovered jobs by user and career profile, so the dashboard can show opportunities found while the user was offline.
- Scans connected Gmail job leads and recruiter/interview replies hourly when a user has enabled Gmail monitoring.
- Records each user's own discovery counts and last-run timestamps.
- Sends an opt-in daily career digest to the connected Gmail address when the user enables the separate email-digest setting. The digest is sent only by the worker, uses the Gmail send grant, and never sends applications or recruiter replies.

The default for background job search and Gmail monitoring is **off**. A user must sign in and opt in from Settings. Gmail monitoring also requires a connected Gmail account.

## Important current boundaries

- The daily report metrics API is available at `GET /api/reports/daily`. The worker also sends the opt-in daily Gmail digest when the user has enabled it and the connected account has the `gmail.send` grant. Failed sends are throttled for 24 hours to avoid repeated token refresh attempts.
- The default public job-feed providers are Arbeitnow, Remotive and RemoteOK. Operators can additionally configure public Greenhouse board slugs with `GREENHOUSE_BOARDS` and Lever site names with `LEVER_SITES` (comma-separated). LinkedIn, Naukri, Indeed, Foundit and Internshala are not connected by this worker. Add those only through permitted APIs/feeds or approved integrations.
- Gmail monitoring reads/classifies messages. The worker may send only the daily summary after the user explicitly enables the email-digest setting. A separate user-triggered Gmail application-email endpoint can send a selected profile's linked resume after explicit confirmation. Users must connect/reconnect Gmail and approve the `gmail.send` OAuth scope. The worker never sends applications or recruiter replies automatically.
- No job application is submitted by this worker. The application approval endpoint only marks an application ready for the next step; it does not submit an external form. CAPTCHA, OTP and site protections are not bypassed.
- ATS checks, skill-gap estimates, cover-letter templates, interview question prompts, interview-answer rubric feedback and scam screening include heuristic/template-based helpers. The separate AI Career Copilot can use an OpenAI-compatible provider when `AI_API_KEY` is configured; without that key, provider-backed AI responses are unavailable. Neither heuristic nor AI output is a guaranteed ATS/scam verdict.
- Separate career profiles, profile-linked resumes, profile-specific matching and application-to-resume references are supported (up to four profile/resume slots per user).
- A worker process must remain running in production. If it is stopped, scheduled work pauses and resumes when it starts again.

## Production launch checklist

Before opening public registration to general users, complete and verify all of the following:

- HTTPS, production PostgreSQL, backups and a reviewed migration/rollback process.
- A persistent disk or private object-storage service for resume files. The API readiness endpoint intentionally remains not-ready in production until persistent resume storage is configured and writable.
- A strong shared `JWT_SECRET` on both API and worker, exact production `CORS_ORIGINS`, Gmail OAuth redirect URI and encryption key.
- SMTP credentials and a real account verification/password-reset delivery test before public signup.
- Redis on the API before running multiple API replicas; process-local rate limits are not shared between replicas.
- Gmail OAuth testing with the actual Google consent configuration and the required read/send scopes.
- Worker deployment using the same PostgreSQL database and JWT secret as the API, plus a real scheduled-cycle test.
- Monitoring, error alerting, abuse controls, privacy policy, terms, support contact and a documented incident/data-deletion process.
- Multi-user authorization tests, load tests, backup restore tests and an external security review.

The Render Blueprint provisions service definitions, not third-party credentials, Google OAuth approval, persistent storage, or a verified production domain. Keep all secrets in the hosting provider's secret/environment settings, never in Git.
