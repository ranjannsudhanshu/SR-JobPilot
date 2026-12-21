from datetime import datetime, timedelta, timezone
import base64
import re
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import parseaddr
from pathlib import Path
from urllib.parse import urlencode, urlparse

import httpx
import jwt
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.config import settings
from app.db import get_db
from app.models.automation import GmailConnection, JobApplication, JobLead
from app.models.career_profile import CareerProfile
from app.models.resume import ResumeDocument
from app.models.user import User
from app.services.gmail_jobs import encrypt_refresh_token, scan_gmail_jobs, scan_gmail_hr_messages
from app.services.resumes import resolve_resume_path
from app.models.reporting import FollowUpTask, HRMessage


router = APIRouter(prefix="/api/automation", tags=["Email job automation"])
GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"
GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/gmail.send"


def _oauth_ready():
    if not settings.gmail_client_id or not settings.gmail_client_secret or not settings.gmail_redirect_uri:
        raise HTTPException(503, "Configure GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET and GMAIL_REDIRECT_URI first.")
    if not settings.gmail_token_encryption_key:
        raise HTTPException(503, "Configure GMAIL_TOKEN_ENCRYPTION_KEY first.")


@router.get("/gmail/connect")
def connect_gmail(current_user: User = Depends(get_current_user)):
    _oauth_ready()
    state = jwt.encode(
        {"sub": str(current_user.id), "purpose": "gmail_connect", "exp": datetime.now(timezone.utc) + timedelta(minutes=10)},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    params = {
        "client_id": settings.gmail_client_id,
        "redirect_uri": settings.gmail_redirect_uri,
        "response_type": "code",
        "scope": GMAIL_SCOPE + " https://www.googleapis.com/auth/userinfo.email",
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return {"success": True, "authorization_url": GOOGLE_AUTH + "?" + urlencode(params)}


@router.get("/gmail/callback", response_class=HTMLResponse)
async def gmail_callback(code: str = Query(...), state: str = Query(...), db: Session = Depends(get_db)):
    _oauth_ready()
    try:
        payload = jwt.decode(state, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        if payload.get("purpose") != "gmail_connect":
            raise ValueError("wrong purpose")
        user_id = int(payload["sub"])
    except Exception:
        raise HTTPException(400, "Invalid or expired Gmail connection state.")
    async with httpx.AsyncClient(timeout=20) as client:
        token_response = await client.post(GOOGLE_TOKEN, data={
            "code": code,
            "client_id": settings.gmail_client_id,
            "client_secret": settings.gmail_client_secret,
            "redirect_uri": settings.gmail_redirect_uri,
            "grant_type": "authorization_code",
        })
        if token_response.is_error:
            raise HTTPException(400, "Google authorization could not be completed.")
        tokens = token_response.json()
        refresh_token = tokens.get("refresh_token")
        if not refresh_token:
            raise HTTPException(400, "Google did not provide a refresh token. Reconnect and approve offline access.")
        info = await client.get("https://www.googleapis.com/oauth2/v2/userinfo", headers={"Authorization": f"Bearer {tokens['access_token']}"})
        if info.is_error:
            raise HTTPException(502, "Could not verify the connected Gmail address.")
        gmail_email = info.json().get("email", "")
    connection = db.query(GmailConnection).filter_by(user_id=user_id).first()
    if connection:
        connection.gmail_email = gmail_email
        connection.refresh_token_encrypted = encrypt_refresh_token(refresh_token)
    else:
        db.add(GmailConnection(user_id=user_id, gmail_email=gmail_email, refresh_token_encrypted=encrypt_refresh_token(refresh_token)))
    db.commit()
    return HTMLResponse("<h2>Gmail connected to SR JobPilot</h2><p>You can close this tab and return to your dashboard.</p>")


@router.post("/gmail/send-application")
async def send_application_email(payload: dict = Body(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Sending is an explicit user-triggered action; no background auto-send is enabled.
    if payload.get("confirm_send") is not True:
        raise HTTPException(400, "Explicit send confirmation is required.")
    recipient = str(payload.get("recipient") or "").strip()
    subject = str(payload.get("subject") or "").strip()[:250]
    body = str(payload.get("body") or "").strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", recipient):
        raise HTTPException(422, "Enter a valid recipient email address.")
    if not subject or not body:
        raise HTTPException(422, "Email subject and message are required.")
    profile_id = payload.get("career_profile_id")
    resume_id = payload.get("resume_document_id")
    profile = db.query(CareerProfile).filter_by(id=profile_id, user_id=current_user.id).first() if profile_id else None
    resume = db.query(ResumeDocument).filter_by(id=resume_id, user_id=current_user.id).first() if resume_id else None
    if not profile or not resume or resume.career_profile_id != profile.id:
        raise HTTPException(422, "Select a resume that belongs to the chosen career profile.")
    connection = db.query(GmailConnection).filter_by(user_id=current_user.id).first()
    if not connection:
        raise HTTPException(400, "Connect Gmail before sending an application email.")
    if not settings.gmail_client_id or not settings.gmail_client_secret:
        raise HTTPException(503, "Gmail OAuth is not configured.")
    from app.services.gmail_jobs import decrypt_refresh_token
    async with httpx.AsyncClient(timeout=30) as client:
        token_response = await client.post(GOOGLE_TOKEN, data={
            "client_id": settings.gmail_client_id,
            "client_secret": settings.gmail_client_secret,
            "refresh_token": decrypt_refresh_token(connection.refresh_token_encrypted),
            "grant_type": "refresh_token",
        })
        if token_response.is_error:
            raise HTTPException(502, "Gmail token refresh failed. Reconnect Gmail and approve the sending permission.")
        access_token = token_response.json().get("access_token")
        if not access_token:
            raise HTTPException(502, "Google did not return an access token.")
        file_path = resolve_resume_path(current_user.id, resume.file_path)
        if not file_path.is_file():
            raise HTTPException(404, "The selected resume file is no longer available.")
        attachment = file_path.read_bytes()
        if len(attachment) > 5 * 1024 * 1024:
            raise HTTPException(413, "Resume attachment exceeds the 5 MB sending limit.")
        message = MIMEMultipart()
        message["To"] = recipient
        message["Subject"] = subject
        message["From"] = connection.gmail_email
        message.attach(MIMEText(body, "plain", "utf-8"))
        part = MIMEApplication(attachment, _subtype="octet-stream")
        part.add_header("Content-Disposition", "attachment", filename=resume.original_filename)
        message.attach(part)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii").rstrip("=")
        sent = await client.post(f"{GMAIL_API}/messages/send", headers={"Authorization": f"Bearer {access_token}"}, json={"raw": raw})
        if sent.status_code == 403:
            raise HTTPException(403, "Gmail sending permission is missing. Disconnect and reconnect Gmail, then approve the new send permission.")
        if sent.is_error:
            raise HTTPException(502, "Gmail could not send this message. Check the recipient and reconnect Gmail if needed.")
        result = sent.json()
    return {"success": True, "message_id": result.get("id"), "thread_id": result.get("threadId"), "recipient": recipient, "resume_filename": resume.original_filename, "message": "Gmail confirmed the message was sent."}


@router.get("/gmail/status")
def gmail_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    connection = db.query(GmailConnection).filter_by(user_id=current_user.id).first()
    return {"connected": bool(connection), "email": connection.gmail_email if connection else None}


@router.delete("/gmail/disconnect")
def disconnect_gmail(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    connection = db.query(GmailConnection).filter_by(user_id=current_user.id).first()
    if connection:
        db.delete(connection)
        db.commit()
    return {"success": True, "connected": False}


@router.post("/gmail/scan")
async def scan_email_for_jobs(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    connection = db.query(GmailConnection).filter_by(user_id=current_user.id).first()
    if not connection:
        raise HTTPException(400, "Connect Gmail before scanning job emails.")
    return await scan_gmail_jobs(db, connection, current_user.id)


@router.post("/gmail/scan-replies")
async def scan_hr_replies(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    connection = db.query(GmailConnection).filter_by(user_id=current_user.id).first()
    if not connection:
        raise HTTPException(400, "Connect Gmail before scanning HR replies.")
    return await scan_gmail_hr_messages(db, connection, current_user.id)


@router.post("/hr-messages/{message_id}/reply")
async def reply_to_hr_message(message_id: int, payload: dict = Body(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.get("confirm_send") is not True:
        raise HTTPException(400, "Explicit confirmation is required before sending a recruiter reply.")
    body = str(payload.get("body") or "").strip()
    if len(body) < 10 or len(body) > 5000:
        raise HTTPException(422, "Reply must contain between 10 and 5,000 characters.")
    row = db.query(HRMessage).filter_by(id=message_id, user_id=current_user.id).first()
    if not row:
        raise HTTPException(404, "HR message not found.")
    connection = db.query(GmailConnection).filter_by(user_id=current_user.id).first()
    if not connection:
        raise HTTPException(400, "Connect Gmail before replying.")
    if not settings.gmail_client_id or not settings.gmail_client_secret:
        raise HTTPException(503, "Gmail OAuth is not configured.")
    from app.services.gmail_jobs import decrypt_refresh_token
    async with httpx.AsyncClient(timeout=30) as client:
        token_response = await client.post(GOOGLE_TOKEN, data={"client_id": settings.gmail_client_id, "client_secret": settings.gmail_client_secret, "refresh_token": decrypt_refresh_token(connection.refresh_token_encrypted), "grant_type": "refresh_token"})
        if token_response.is_error:
            raise HTTPException(502, "Gmail token refresh failed. Reconnect Gmail.")
        access_token = token_response.json().get("access_token")
        if not access_token:
            raise HTTPException(502, "Google did not return an access token.")
        headers = {"Authorization": f"Bearer {access_token}"}
        original_response = await client.get(f"{GMAIL_API}/messages/{row.gmail_message_id}", headers=headers, params={"format": "metadata", "metadataHeaders": ["From", "Reply-To", "Subject", "Message-ID", "References"]})
        if original_response.is_error:
            raise HTTPException(502, "Could not load the original recruiter email. Reconnect Gmail and scan replies again.")
        original = original_response.json()
        original_headers = (original.get("payload") or {}).get("headers") or []
        header_map = {item.get("name", "").lower(): item.get("value", "") for item in original_headers}
        recipient = parseaddr(header_map.get("reply-to") or row.sender)[1]
        if not re.fullmatch(r"[^@\\s]+@[^@\\s]+\\.[^@\\s]+", recipient):
            raise HTTPException(422, "The original message does not contain a valid reply address.")
        subject = header_map.get("subject") or row.subject or "Re: your application"
        if not subject.lower().startswith("re:"):
            subject = "Re: " + subject
        message = MIMEText(body, "plain", "utf-8")
        message["To"] = recipient
        message["From"] = connection.gmail_email
        message["Subject"] = subject[:250]
        if header_map.get("message-id"):
            message["In-Reply-To"] = header_map["message-id"]
            references = (header_map.get("references", "") + " " + header_map["message-id"]).strip()
            message["References"] = references[:1500]
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii").rstrip("=")
        sent = await client.post(f"{GMAIL_API}/messages/send", headers=headers, json={"raw": raw, "threadId": original.get("threadId")})
        if sent.status_code == 403:
            raise HTTPException(403, "Gmail send permission is missing. Disconnect and reconnect Gmail, then approve sending permission.")
        if sent.is_error:
            raise HTTPException(502, "Gmail could not send this reply.")
        result = sent.json()
    return {"success": True, "message_id": result.get("id"), "thread_id": result.get("threadId"), "recipient": recipient, "message": "Gmail confirmed the reply was sent."}


@router.get("/hr-messages")
def list_hr_messages(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(HRMessage).filter_by(user_id=current_user.id).order_by(HRMessage.received_at.desc()).limit(100).all()
    return {"success": True, "messages": [{
        "id": row.id, "sender": row.sender, "subject": row.subject,
        "snippet": row.snippet, "category": row.category, "received_at": row.received_at,
    } for row in rows]}


@router.get("/leads")
def list_job_leads(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    leads = db.query(JobLead).filter_by(user_id=current_user.id).order_by(JobLead.created_at.desc()).limit(100).all()
    return {"success": True, "leads": [{
        "id": x.id, "sender": x.sender, "subject": x.subject, "company": x.company,
        "job_title": x.job_title, "apply_url": x.apply_url, "status": x.status,
        "received_at": x.email_received_at,
    } for x in leads]}


@router.post("/leads/{lead_id}/prepare")
def prepare_application(lead_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lead = db.query(JobLead).filter_by(id=lead_id, user_id=current_user.id).first()
    if not lead:
        raise HTTPException(404, "Job lead not found.")
    existing = db.query(JobApplication).filter_by(user_id=current_user.id, lead_id=lead.id).first()
    if existing:
        return {"success": True, "application": {"id": existing.id, "status": existing.status}, "already_prepared": True}
    default_profile = db.query(CareerProfile).filter_by(user_id=current_user.id).order_by(CareerProfile.is_default.desc(), CareerProfile.id.asc()).first()
    selected_resume = db.query(ResumeDocument).filter_by(user_id=current_user.id, career_profile_id=default_profile.id).order_by(ResumeDocument.uploaded_at.desc()).first() if default_profile else None
    application = JobApplication(user_id=current_user.id, lead_id=lead.id, company=lead.company, job_title=lead.job_title, application_url=lead.apply_url, status="needs_review", career_profile_id=default_profile.id if default_profile else None, resume_document_id=selected_resume.id if selected_resume else None, notes="Created from a Gmail job-related email. Verify role, company, selected profile and resume before proceeding.")
    db.add(application)
    lead.status = "prepared"
    db.commit()
    db.refresh(application)
    return {"success": True, "application": {"id": application.id, "status": application.status}}


@router.get("/applications")
def list_applications(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(JobApplication).filter_by(user_id=current_user.id).order_by(JobApplication.updated_at.desc()).limit(200).all()
    return {"success": True, "applications": [{
        "id": x.id, "company": x.company, "job_title": x.job_title, "application_url": x.application_url,
        "status": x.status, "notes": x.notes, "career_profile_id": x.career_profile_id, "resume_document_id": x.resume_document_id, "created_at": x.created_at, "updated_at": x.updated_at, "source": "Email lead" if x.lead_id else ("Company/job link" if x.application_url else "Manual entry"),
    } for x in rows]}


@router.post("/applications", status_code=201)
def create_application(payload: dict = Body(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    company = str(payload.get("company", "")).strip()[:250]
    job_title = str(payload.get("job_title", "")).strip()[:300]
    if not company or not job_title:
        raise HTTPException(422, "Company and job title are required.")
    status = str(payload.get("status", "planning")).strip().lower()
    allowed = {"planning", "needs_review", "applied", "interview", "rejected", "offer", "withdrawn"}
    if status not in allowed:
        raise HTTPException(422, "Unsupported application status.")
    profile_id = payload.get("career_profile_id")
    resume_id = payload.get("resume_document_id")
    selected_profile = None
    selected_resume = None
    if profile_id is not None:
        selected_profile = db.query(CareerProfile).filter_by(id=profile_id, user_id=current_user.id).first()
        if not selected_profile:
            raise HTTPException(404, "Selected career profile not found.")
    if resume_id is not None:
        selected_resume = db.query(ResumeDocument).filter_by(id=resume_id, user_id=current_user.id).first()
        if not selected_resume:
            raise HTTPException(404, "Selected resume not found.")
        if selected_profile and selected_resume.career_profile_id != selected_profile.id:
            raise HTTPException(422, "The selected resume does not belong to the selected career profile.")
        if not selected_profile and selected_resume.career_profile_id:
            selected_profile = db.query(CareerProfile).filter_by(id=selected_resume.career_profile_id, user_id=current_user.id).first()
    application = JobApplication(
        user_id=current_user.id, company=company, job_title=job_title,
        application_url=(str(payload.get("application_url", "")).strip()[:1500] or None),
        status=status, notes=(str(payload.get("notes", "")).strip()[:5000] or None),
        career_profile_id=selected_profile.id if selected_profile else None,
        resume_document_id=selected_resume.id if selected_resume else None,
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    return {"success": True, "application": {"id": application.id, "company": application.company, "job_title": application.job_title, "application_url": application.application_url, "status": application.status, "notes": application.notes, "career_profile_id": application.career_profile_id, "resume_document_id": application.resume_document_id, "created_at": application.created_at, "updated_at": application.updated_at}}


@router.patch("/applications/{application_id}")
def update_application(application_id: int, payload: dict = Body(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    application = db.query(JobApplication).filter_by(id=application_id, user_id=current_user.id).first()
    if not application:
        raise HTTPException(404, "Application not found.")
    if "status" in payload:
        status = str(payload["status"]).strip().lower()
        allowed = {"planning", "needs_review", "applied", "interview", "rejected", "offer", "withdrawn"}
        if status not in allowed:
            raise HTTPException(422, "Unsupported application status.")
        previous_status = application.status
        if previous_status != status:
            audit = f"Status changed: {previous_status} -> {status} ({datetime.now(timezone.utc).isoformat()})"
            application.notes = ((application.notes or "") + "\n" + audit).strip()[-5000:]
        application.status = status
    if "notes" in payload:
        application.notes = str(payload["notes"]).strip()[:5000] or None
    if "application_url" in payload:
        application.application_url = str(payload["application_url"]).strip()[:1500] or None
    application.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(application)
    return {"success": True, "application": {"id": application.id, "status": application.status, "notes": application.notes, "updated_at": application.updated_at}}



@router.get("/applications/{application_id}/readiness")
def application_readiness(application_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Preflight an application using the user's own profile and linked resume; never submits a form."""
    application = db.query(JobApplication).filter_by(id=application_id, user_id=current_user.id).first()
    if not application:
        raise HTTPException(404, "Application not found.")

    profile = db.query(CareerProfile).filter_by(id=application.career_profile_id, user_id=current_user.id).first() if application.career_profile_id else None
    resume = db.query(ResumeDocument).filter_by(id=application.resume_document_id, user_id=current_user.id).first() if application.resume_document_id else None
    resume_valid = bool(resume and profile and resume.career_profile_id == profile.id and resolve_resume_path(current_user.id, resume.file_path).is_file())
    required = []
    recommended = []
    def check(label, value, target):
        if not value or not str(value).strip():
            target.append(label)
    if not profile:
        required.extend(["Career profile", "Contact name", "Contact email", "Contact phone", "Education", "Skills"])
    else:
        check("Contact name", profile.contact_name, required)
        check("Contact email", profile.contact_email, required)
        check("Contact phone", profile.contact_phone, recommended)
        check("Education", profile.education, required)
        check("Skills", profile.skills, required)
        check("Experience or projects", profile.experience or profile.projects, recommended)
        check("Professional summary", profile.summary or profile.headline, recommended)
    if not resume_valid:
        required.append("A resume linked to this career profile")
    url_valid = False
    if not application.application_url:
        required.append("Verified application URL")
        host = None
        ats = "unknown"
    else:
        parsed = urlparse(application.application_url.strip())
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not host or "." not in host or parsed.username or parsed.password:
            required.append("A valid HTTPS application URL")
            ats = "invalid_or_unverified"
        else:
            url_valid = True
        if url_valid and (host == "boards.greenhouse.io" or host.endswith(".greenhouse.io")):
            ats = "Greenhouse"
        elif url_valid and (host == "jobs.lever.co" or host.endswith(".lever.co")):
            ats = "Lever"
        elif url_valid and (host == "jobs.ashbyhq.com" or host.endswith(".ashbyhq.com")):
            ats = "Ashby"
        elif url_valid and host.endswith(".myworkdayjobs.com"):
            ats = "Workday"
        elif url_valid and host.endswith(".smartrecruiters.com"):
            ats = "SmartRecruiters"
        elif url_valid:
            ats = "External careers site"
    core_checks = [bool(profile and profile.contact_name), bool(profile and profile.contact_email), bool(profile and profile.education), bool(profile and profile.skills), resume_valid, url_valid]
    readiness = round(sum(core_checks) / len(core_checks) * 100)
    return {
        "success": True,
        "application_id": application.id,
        "company": application.company,
        "job_title": application.job_title,
        "readiness_score": readiness,
        "ready_for_review": not required,
        "ats_platform": ats,
        "host": host,
        "required_items": required,
        "recommended_items": recommended,
        "checks": {
            "career_profile_linked": bool(profile),
            "resume_linked_and_available": resume_valid,
            "application_url_https": url_valid,
        },
        "next_step": "Review the employer's official form, verify every prefilled field, and submit it yourself. CAPTCHA, OTP and legal declarations always require your direct action.",
        "notice": "This is a profile/resume readiness check only. SR JobPilot has not opened, filled or submitted the employer's application form.",
    }


@router.post("/applications/{application_id}/approve")
def approve_application(application_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    application = db.query(JobApplication).filter_by(id=application_id, user_id=current_user.id).first()
    if not application:
        raise HTTPException(404, "Application not found.")
    if application.status not in {"planning", "needs_review"}:
        raise HTTPException(409, "Only applications in Planning or Needs Review can enter the approval step.")
    # Enforce the same full preflight on the server; the UI cannot bypass this gate.
    preflight = application_readiness(application_id, current_user, db)
    if not preflight["ready_for_review"]:
        missing = ", ".join(preflight["required_items"])
        raise HTTPException(409, "Application is not ready for approval. Complete these required items first: " + missing)
    application.status = "approved_to_apply"
    now = datetime.now(timezone.utc)
    audit = f"Application approved by user for manual external submission on {now.isoformat()}. Readiness score: {preflight['readiness_score']}%."
    application.notes = ((application.notes or "") + "\\n" + audit).strip()[-5000:]
    application.updated_at = now
    db.commit()
    return {"success": True, "status": application.status, "readiness_score": preflight["readiness_score"], "message": "Application passed the readiness gate and was approved for your manual review on the employer site. SR JobPilot did not submit it."}


@router.post("/applications/{application_id}/confirm-submission")
def confirm_application_submission(application_id: int, payload: dict = Body(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Record an employer-confirmed submission; this does not submit the external form."""
    if payload.get("confirm_submission") is not True:
        raise HTTPException(400, "Explicit submission confirmation is required.")
    reference = str(payload.get("confirmation_reference") or "").strip()[:500]
    if len(reference) < 3:
        raise HTTPException(422, "Enter the employer confirmation ID, confirmation URL, or other reference.")
    application = db.query(JobApplication).filter_by(id=application_id, user_id=current_user.id).first()
    if not application:
        raise HTTPException(404, "Application not found.")
    if application.status != "approved_to_apply":
        raise HTTPException(409, "Approve this application before recording its submission.")
    if not application.application_url:
        raise HTTPException(400, "The original application URL is missing.")
    application.status = "submitted"
    prior = application.notes or ""
    audit = f"Submission manually confirmed by user on {datetime.now(timezone.utc).isoformat()}. Employer reference: {reference}"
    application.notes = (prior + "\\n" + audit).strip()[-5000:]
    application.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(application)
    return {"success": True, "status": application.status, "message": "Submission confirmation recorded. SR JobPilot did not submit the external form."}



@router.post("/applications/{application_id}/follow-up", status_code=201)
def create_application_followup(application_id: int, payload: dict = Body(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    application = db.query(JobApplication).filter_by(id=application_id, user_id=current_user.id).first()
    if not application:
        raise HTTPException(404, "Application not found.")
    title = str(payload.get("title") or f"Follow up with {application.company} about {application.job_title}").strip()[:300]
    if len(title) < 3:
        raise HTTPException(422, "Follow-up title must contain at least 3 characters.")
    try:
        due_at = datetime.fromisoformat(str(payload.get("due_at", "")).replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(422, "Enter a valid follow-up date and time.")
    if due_at.tzinfo is None:
        raise HTTPException(422, "Follow-up date must include a timezone.")
    if due_at <= datetime.now(timezone.utc):
        raise HTTPException(422, "Follow-up date must be in the future.")
    task = FollowUpTask(user_id=current_user.id, application_id=application.id, title=title, due_at=due_at)
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"success": True, "follow_up": {"id": task.id, "title": task.title, "application_id": task.application_id, "due_at": task.due_at, "status": task.status}, "message": "Reminder created. No email or recruiter message was sent."}
