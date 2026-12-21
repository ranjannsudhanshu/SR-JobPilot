# SR JobPilot — Starter

AI-assisted, multi-user job discovery and application management platform.

## Phase 1 starter
- FastAPI backend
- React + TypeScript + Vite frontend
- PostgreSQL-ready configuration
- Health endpoint
- Initial user/job/application domain layout

This is a foundation, not a finished job automation product. Job-source connectors and application submission must be added incrementally using permitted APIs/feeds and user-authorized workflows.

## Requirements
- Python 3.11+
- Node.js 20+
- PostgreSQL 15+ (optional for the first local smoke test)

## Run backend (Windows PowerShell)
```powershell
cd server
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000/docs

## Run frontend (second terminal)
```powershell
cd client
npm install
Copy-Item .env.example .env
npm run dev
```
Open the Vite URL shown in the terminal.

## Safety defaults
- No applications are submitted by this starter.
- Auto-apply requires explicit user consent, verified profile data, source-specific permission, and confirmation of successful submission.
- CAPTCHA, OTP, legal declarations, and sensitive questions require the user.
