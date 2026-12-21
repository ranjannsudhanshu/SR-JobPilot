# SR JobPilot local application autofill agent

This local helper opens a visible Chromium window for supported Greenhouse, Lever and Ashby application pages. It fills recognizable contact/profile fields and attaches the selected resume when a resume upload control is identifiable.

## Setup (Windows)

```powershell
cd application-agent
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```

## Run

1. In SR JobPilot, create an application with its official HTTPS application URL.
2. Link the correct career profile and resume.
3. Call the authenticated endpoint `GET /api/automation/applications/{id}/autofill-package` and save its JSON response as `autofill-package.json`. The dashboard integration will expose this download action.
4. Run:

```powershell
python apply.py .\autofill-package.json
```

The package contains personal information and the resume in base64. Keep it private and delete it after use.

## Safety and limitations

- Supported ATS hosts: Greenhouse, Lever and Ashby.
- This is a conservative label/name-based autofill assistant; employer forms vary and every field must be reviewed.
- It never clicks Submit/Apply, never accepts legal declarations, and never attempts CAPTCHA, OTP, password or eligibility controls.
- Some custom dropdowns, multi-step forms, screening questions and dynamic widgets require manual completion.
- It does not claim an application was submitted. Record submission only after the employer confirms it.
