# SR JobPilot

SR JobPilot is an AI-assisted job discovery and application workspace built with FastAPI, SQLAlchemy, React, TypeScript and Vite.

## Current capabilities

- Multi-user registration, login and JWT-protected APIs.
- Candidate profile and PDF/DOCX resume upload and text extraction.
- Resume skill extraction scans readable resume prose for a curated, whole-word skills catalogue; matching remains heuristic and should be checked against the candidate profile.
- Resume analysis that extracts candidate information for review.
- Public job discovery through Arbeitnow, Remotive and RemoteOK; optional operator-configured Greenhouse, Lever and Ashby boards; search, category, location, remote and skill-match filters.
- Gmail job-email intake using Google OAuth read permission, plus user-confirmed Gmail sending and recruiter replies when the send scope is approved.
- Job leads extracted from recent Gmail messages and stored per user.
- Application preparation, persistent saved jobs, follow-up reminders, user-scoped review queue and manual employer-confirmation recording.
- Career helpers for heuristic ATS checks, skill-gap roadmaps with saved weekly progress, cover-letter templates, interview question generation, answer-practice rubric feedback, scam-warning screening and user-entered offer comparison.
- Encrypted Gmail refresh-token storage using Fernet.
- Optional daily Gmail career digest, disabled by default and sent only after explicit user opt-in.

## Optional Greenhouse and Lever job boards

The public job-board APIs for Greenhouse and Lever can be enabled for specific employer boards without scraping login-protected sites. In `server/.env`, configure comma-separated board identifiers:

```env
GREENHOUSE_BOARDS=board_slug_one,board_slug_two
LEVER_SITES=site_name_one,site_name_two
ASHBY_BOARDS=board_name_one,board_name_two
```

These identifiers are the public board slugs/site names used by the employer's official job board URL. Leave all three values blank to use the three default public feeds only. Ashby boards use Ashby’s public posting API. Each configured board is fetched independently; an unavailable board is reported as temporarily unavailable and does not block other providers. Add the same `ASHBY_BOARDS` comma-separated variable to the Render API and worker services when deploying. This does not connect LinkedIn, Naukri, Indeed, Foundit or Internshala, and it does not provide application-submission credentials.

## Administrator setup\n\nSet `ADMIN_EMAILS` in the server environment to a comma-separated allowlist of administrator email addresses, then restart the API. Existing accounts matching the allowlist are promoted to the administrator role during the additive startup migration; new matching signups receive the role automatically. Do not expose this setting in the frontend. The admin dashboard provides aggregate metrics and account activation controls, but does not expose private resume contents or Gmail message content. Authentication endpoints have process-local rate limits; use a shared Redis-backed limiter before scaling the API across multiple instances.\n\n## Gmail job-intake setup

1. Create a Google Cloud project and configure the OAuth consent screen.
2. Create an OAuth 2.0 Client ID with application type **Web application**.
3. Add this authorized redirect URI:
   `http://127.0.0.1:8001/api/automation/gmail/callback`
4. Copy `server/.env.example` to `server/.env` and fill in `GMAIL_CLIENT_ID` and `GMAIL_CLIENT_SECRET`.
5. Generate an encryption key:
   ```powershell
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
6. Put the generated value in `GMAIL_TOKEN_ENCRYPTION_KEY`. Keep it private and back it up securely; losing it means connected Gmail accounts must reconnect.
7. Restart the API, sign in, then call `GET /api/automation/gmail/connect` with the user's Bearer token and open the returned `authorization_url`.
8. Call `POST /api/automation/gmail/scan` to inspect recent job-related email and create job leads.

Gmail scanning searches recent messages using job-related query terms and stores parsed lead metadata, not full email bodies. The OAuth consent includes Gmail read and send scopes. Sending an application email or recruiter reply is a separate, explicit user-confirmed action; there is no background auto-send. Users can disconnect Gmail using `DELETE /api/automation/gmail/disconnect`.

## Optional daily email digest

The dashboard's cloud-agent settings include a separate **Email me a daily career digest** opt-in. It is disabled by default. When enabled, the deployed background worker sends a short summary to the connected Gmail address no more than once per 24 hours. The user must have connected Gmail with the gmail.send permission; users with older read-only consent must reconnect and approve the additional scope. The digest contains counts only and never sends applications or recruiter replies.

## Application automation safety

JobPilot can identify job-related email, prepare application records and maintain a per-user review queue. It does **not** silently submit applications, invent candidate answers, bypass CAPTCHA/OTP, or accept legal declarations. An application must be reviewed by the user before any external submission. The current approval endpoint records that a lead is approved for the next step; it does not claim that an external application was submitted.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/automation/gmail/connect` | Start Gmail OAuth |
| GET | `/api/automation/gmail/callback` | OAuth callback |
| GET | `/api/automation/gmail/status` | Check connection |
| POST | `/api/automation/gmail/scan` | Scan recent job-related emails |
| POST | `/api/automation/gmail/scan-replies` | Scan recruiter and HR replies |
| POST | `/api/automation/gmail/send-application` | Send a user-confirmed application email with an owned resume |
| POST | `/api/automation/hr-messages/{id}/reply` | Send a user-confirmed recruiter reply |
| DELETE | `/api/automation/gmail/disconnect` | Remove Gmail connection |
| GET | `/api/health/ready` | Production deployment preflight |
| GET | `/api/account/export` | Export the authenticated user's workspace |
| DELETE | `/api/account` | Delete the authenticated user's workspace after password confirmation |
| GET | `/api/automation/leads` | List detected job leads |
| POST | `/api/automation/leads/{id}/prepare` | Prepare an application for review |
| GET | `/api/automation/applications` | List application records |
| POST | `/api/automation/applications/{id}/approve` | Mark an application approved for the next step |

## Local development

### Backend (Windows PowerShell)

```powershell
cd server
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Open http://127.0.0.1:8001/docs.

### Frontend

```powershell
cd client
npm install
Copy-Item .env.example .env
npm run dev
```

## Production checklist

- Use HTTPS and production OAuth redirect URIs.
- Use PostgreSQL and a persistent encrypted secret store.
- Set a strong unique JWT secret and Fernet encryption key.
- Configure exact production CORS origins.
- Add database migrations before schema changes in production.
- Complete provider-specific job source integrations and end-to-end tests before enabling any application submission workflow.


## Learning plans and offer comparison

Generated learning roadmaps are saved against the authenticated user's selected career profile. Weekly task completion is stored per plan and can be updated from the Career Insights screen. Offer comparison is a calculator for figures entered by the user; it is not salary-market research and excludes tax, equity, benefits, vesting and cost-of-living differences.

Company lead research can also surface live vacancies from operator-configured public Greenhouse and Lever boards. These are public listings, not hidden vacancies; external application submission remains user-controlled.


## Optional Render deployment

The repository includes a Render Blueprint for the API and separate background worker. During Blueprint setup, provide the same PostgreSQL `DATABASE_URL` to both services, a strong `JWT_SECRET`, production `CORS_ORIGINS` and the required Gmail/SMTP values if those features are enabled. The worker runs separately from the web API; enabling it in the Blueprint does not bypass missing credentials or provider permissions. Review the service environment and deploy logs before enabling user background monitoring.


## Recruiter reply workflow and salary research

Gmail recruiter messages can be classified and displayed with editable reply drafts. Replies are sent only from an explicit per-message confirmation; there is no background auto-reply. Interview scheduling, offer acceptance and compensation commitments must be reviewed and authored by the user. Gmail sending requires the approved OAuth send scope and Google OAuth app configuration.

Salary research opens searches on multiple compensation sources rather than inventing a market range. Compare role, city, seniority, posting date and total-compensation components before making decisions. Offer comparison only calculates figures entered by the user.

## Production rate limiting

For multi-instance production deployments, configure `REDIS_URL` on the API service. Redis-backed counters are shared across API replicas. Without it, the API uses process-local limits, which are suitable only for a single instance or development. If configured Redis is unavailable, authentication endpoints fail closed with HTTP 503.


## Optional AI Career Copilot

The Career Insights and Interview Coach screens include a grounded AI assistant. It uses the selected user's career profile, optional linked resume text and optional job description to answer career questions. It does not send applications, send recruiter messages or invent candidate experience. Configure an OpenAI-compatible provider on the server only:

```env
AI_API_KEY=your-provider-key
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
AI_REQUEST_TIMEOUT_SECONDS=35
```

Never put the provider key in the React/Vite environment or commit it. The endpoint is disabled with a clear setup message when no key is configured. Compatible providers must expose the `/chat/completions` API shape.


## Application approval gate

The approval endpoint now enforces the complete server-side readiness preflight. An application cannot enter `approved_to_apply` unless its owner has a valid HTTPS application URL, a linked profile with required contact/education/skills fields, and an available resume linked to that profile. Approval is audited in the application notes. This is permission for the user to continue manually on the employer's website; it does not fill or submit external forms. CAPTCHA, OTP, eligibility declarations and final submission remain under the user's direct control.


## Job listing quality and freshness

Job feeds now reject non-HTTPS or malformed application links, normalize tracking parameters for stable duplicate detection, and deduplicate by canonical listing URL rather than title/company alone (so distinct locations/requisitions are retained). Search matching uses role tokens as a fallback for multi-word role phrases. Listings expose an age/freshness hint when the provider supplies a date, plus match reasons and an experience-level signal. These are heuristics only: provider dates can be missing or stale, and users should verify the employer's original posting before applying. The dashboard action is labelled 'Track application' because it creates a planning record; it does not mean an external application was submitted.


## Production readiness and persistent resume storage

Use `GET /api/health/ready` before opening public signup. It verifies the database connection, PostgreSQL usage, JWT strength, CORS configuration and resume storage without returning secrets. In production it returns HTTP 503 until PostgreSQL, strong JWT, exact CORS, durable resume storage and SMTP email delivery are configured. SMTP is required because public signup verification and account recovery depend on it.

Resume files must not live on an ephemeral container filesystem. For Render, create and mount a persistent disk on the **web service** (for example, mount path `/var/data`), then set:

```env
RESUME_UPLOAD_DIR=/var/data/resumes
RESUME_STORAGE_PERSISTENT=true
```

The Render Blueprint exposes these settings but intentionally does not create a paid disk automatically. Confirm disk pricing and attach it in the Render dashboard before setting the persistence flag to true. Keep the worker and API on the same PostgreSQL database; the worker does not need direct resume-file access.

## Regression tests

Install test dependencies and run from the server directory:

```powershell
pip install -r requirements-dev.txt
$env:JWT_SECRET = "local-test-secret-change-this-to-a-long-random-value"
$env:PYTHONPATH = "."
pytest -q
```

CI now compiles the backend, imports the API and worker, runs backend regression tests, and builds the React/TypeScript frontend.

## ATS application autofill assistant (local, user-controlled)

SR JobPilot now includes an ATS-aware autofill preparation workflow for public Greenhouse, Lever and Ashby application URLs. In the Application Tracker, use **Prepare automatic form fill** on an application with an owned career profile and linked resume. The API returns a private JSON package containing the selected profile fields and resume; keep this file on your own device and delete it after use.

Set up the local visible-browser helper:

```powershell
cd application-agent
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```

Run it with the downloaded package:

```powershell
python apply.py .\sr-jobpilot-autofill-APPLICATION_ID.json
```

The local agent opens the employer page, fills recognizable contact/profile fields, and uploads the selected resume when a resume control is detected. It deliberately does not click Submit/Apply, interact with CAPTCHA or OTP, accept legal declarations, or invent answers to screening questions. Review all fields and complete any employer-specific questions yourself. It is a conservative helper, not a guarantee that every employer form is supported. The autofill package endpoint is authenticated and enforces application, profile and resume ownership.
