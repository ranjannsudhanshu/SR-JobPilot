# SR JobPilot local application agent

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
3. In SR JobPilot, download the authenticated autofill package for that application.
4. Run:

```powershell
python apply.py .\sr-jobpilot-autofill-APPLICATION_ID.json
```

5. Review every field and uploaded resume in the visible employer page.
6. If the agent finds exactly one clearly labelled final-submit control and no visible CAPTCHA/OTP/password gate, it asks for a one-time confirmation. Type the exact `SUBMIT APPLICATION_ID` phrase shown in the terminal to authorize that single click. Press Enter to skip and submit manually instead.
7. Check the employer's confirmation page/email and record the employer confirmation reference in SR JobPilot. A button click alone is not proof that the employer received the application.

The package contains private profile information and the resume in base64. Keep it on your device and delete it after use.

## Safety and limitations

- Supported ATS hosts: Greenhouse, Lever and Ashby; HTTPS and standard port only.
- Submission is never automatic in the background. Each application requires a fresh, exact confirmation after the user reviews the visible form.
- The agent clicks only one unambiguous, explicitly labelled final-submit control. Generic Next, Continue, Save and Review controls are not treated as submit actions.
- CAPTCHA, OTP, passwords, legal declarations, consent and eligibility questions are never completed or bypassed. Visible CAPTCHA/OTP/password gates block automated submission.
- Screening questions and unknown/custom fields are not guessed. Multi-step forms, custom widgets and ambiguous submit controls may require manual completion.
- The tool does not claim success from a click. Record an application as submitted only after the employer confirms receipt.
