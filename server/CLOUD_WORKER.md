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
- Runs a multi-provider public job-feed search when a user has enabled background search and their configured interval has elapsed.
- Scans connected Gmail job leads and recruiter/interview replies hourly when a user has enabled Gmail monitoring.
- Records each user's own discovery counts and last-run timestamps.

The default for background job search and Gmail monitoring is **off**. A user must sign in and opt in from Settings. Gmail monitoring also requires a connected Gmail account.

## Important current boundaries

- The daily report metrics API is available at `GET /api/reports/daily`; automatic email delivery of the daily digest is not implemented yet.
- The current public job-feed providers are Arbeitnow, Remotive and RemoteOK. LinkedIn, Naukri, Indeed, Foundit and Internshala are not connected by this worker yet. Add those only through permitted APIs/feeds or approved integrations.
- Gmail integration currently reads/classifies messages. It does not send email or attach resumes.
- No job application is submitted by this worker. Auto Apply remains a separate consented integration and must be audited per user.
- A worker process must remain running in production. If it is stopped, scheduled work pauses and resumes when it starts again.

## Production launch checklist

Before opening public registration to general users, configure HTTPS, production Postgres migrations, durable object storage for resumes, account deletion/export, rate limits, monitoring, privacy policy and terms. Keep secrets in the hosting provider's secret/environment settings, never in Git.
