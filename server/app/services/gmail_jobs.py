import base64
import html
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.automation import GmailConnection, JobLead


GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"


def _fernet() -> Fernet:
    key = settings.gmail_token_encryption_key
    if not key:
        raise HTTPException(503, "Gmail integration is not configured: set GMAIL_TOKEN_ENCRYPTION_KEY.")
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError):
        raise HTTPException(503, "GMAIL_TOKEN_ENCRYPTION_KEY must be a valid Fernet key.")


def encrypt_refresh_token(token: str) -> str:
    return _fernet().encrypt(token.encode()).decode()


def decrypt_refresh_token(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        raise HTTPException(503, "Stored Gmail token cannot be decrypted. Reconnect Gmail.")


def decode_part(data: str) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    try:
        return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")
    except Exception:
        return ""


def message_text(payload: dict) -> str:
    chunks: list[str] = []

    def walk(part: dict):
        mime = part.get("mimeType", "")
        body = decode_part((part.get("body") or {}).get("data", ""))
        if body and mime in ("text/plain", "text/html"):
            chunks.append(body)
        for child in part.get("parts") or []:
            walk(child)

    walk(payload or {})
    raw = "\n".join(chunks)
    raw = re.sub(r"(?is)<(?:script|style).*?>.*?</(?:script|style)>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def _header(headers: list[dict], name: str) -> str:
    return next((h.get("value", "") for h in headers if h.get("name", "").lower() == name.lower()), "")


def _first_apply_url(text: str) -> str | None:
    urls = re.findall(r"https?://[^\s<>\"']+", text)
    for url in urls:
        url = url.rstrip(").,;]")
        host = (urlparse(url).hostname or "").lower()
        if host and not any(x in host for x in ("google.com", "gmail.com", "facebook.com", "linkedin.com")):
            if any(word in url.lower() for word in ("apply", "job", "career", "workday", "greenhouse", "lever")):
                return url[:1499]
    return urls[0][:1499] if urls else None


def _candidate_title(subject: str, body: str) -> str:
    candidates = [subject] + re.findall(
        r"(?i)(?:role|position|opening|job title)[:\s-]+([^|\n.]{4,100})",
        body,
    )
    for value in candidates:
        value = re.sub(r"(?i)^(re:|fwd:|job alert:|new job:|application update:)+\s*", "", value).strip()
        if value and len(value) <= 300 and not re.search(r"(?i)newsletter|weekly digest|job alert", value):
            return value
    return "Job opportunity"


def _candidate_company(sender: str, subject: str, body: str) -> str:
    match = re.search(r"(?i)(?:at|from|company)\s+([A-Z][A-Za-z0-9&., -]{1,70})", subject + " " + body)
    if match:
        return match.group(1).strip(" .,-")[:250]
    return sender.split("<")[0].strip().strip('"')[:250] or "Unknown company"


async def scan_gmail_jobs(db: Session, connection: GmailConnection, user_id: int) -> dict:
    if not settings.gmail_client_id or not settings.gmail_client_secret:
        raise HTTPException(503, "Set Gmail OAuth client ID and secret before scanning.")
    refresh_token = decrypt_refresh_token(connection.refresh_token_encrypted)
    async with httpx.AsyncClient(timeout=25) as client:
        token_response = await client.post(GOOGLE_TOKEN_URL, data={
            "client_id": settings.gmail_client_id,
            "client_secret": settings.gmail_client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        })
        if token_response.is_error:
            raise HTTPException(502, "Google token refresh failed. Reconnect Gmail.")
        access_token = token_response.json().get("access_token")
        if not access_token:
            raise HTTPException(502, "Google did not return an access token.")
        headers = {"Authorization": f"Bearer {access_token}"}
        listing = await client.get(f"{GMAIL_API}/messages", headers=headers, params={
            "q": 'newer_than:30d {job jobs hiring vacancy recruiter interview application}',
            "maxResults": 50,
        })
        if listing.is_error:
            raise HTTPException(502, "Gmail could not be searched.")
        messages = listing.json().get("messages", [])
        created = 0
        inspected = 0
        for item in messages:
            message_id = item["id"]
            exists = db.query(JobLead).filter_by(user_id=user_id, gmail_message_id=message_id).first()
            if exists:
                continue
            response = await client.get(f"{GMAIL_API}/messages/{message_id}", headers=headers, params={"format": "full"})
            if response.is_error:
                continue
            data = response.json()
            payload = data.get("payload") or {}
            headers_list = payload.get("headers") or []
            subject = _header(headers_list, "Subject")
            sender = _header(headers_list, "From")
            body = message_text(payload)
            inspected += 1
            combined = f"{subject} {body}".lower()
            if not any(k in combined for k in ("job", "hiring", "vacancy", "career", "interview", "application")):
                continue
            internal_date = data.get("internalDate")
            received_at = datetime.fromtimestamp(int(internal_date) / 1000, tz=timezone.utc) if internal_date else None
            db.add(JobLead(
                user_id=user_id,
                gmail_message_id=message_id,
                sender=sender[:255],
                subject=subject[:500] or "(no subject)",
                company=_candidate_company(sender, subject, body),
                job_title=_candidate_title(subject, body),
                apply_url=_first_apply_url(body),
                email_received_at=received_at,
            ))
            created += 1
        db.commit()
    return {"success": True, "emails_inspected": inspected, "new_job_leads": created}


def classify_hr_message(subject: str, body: str) -> str | None:
    text = f"{subject} {body}".lower()
    interview_terms = ("interview invitation", "schedule an interview", "interview availability", "technical interview", "interview round", "we would like to meet")
    rejection_terms = ("unfortunately", "not be moving forward", "other candidates", "not selected", "regret to inform")
    reply_terms = ("application received", "application update", "thank you for applying", "your application", "shortlisted", "next steps", "recruiter")
    if any(term in text for term in interview_terms):
        return "interview"
    if any(term in text for term in rejection_terms):
        return "rejection"
    if any(term in text for term in reply_terms):
        return "hr_reply"
    return None


async def scan_gmail_hr_messages(db: Session, connection: GmailConnection, user_id: int) -> dict:
    from app.models.reporting import HRMessage

    if not settings.gmail_client_id or not settings.gmail_client_secret:
        raise HTTPException(503, "Set Gmail OAuth client ID and secret before scanning.")
    refresh_token = decrypt_refresh_token(connection.refresh_token_encrypted)
    async with httpx.AsyncClient(timeout=25) as client:
        token_response = await client.post(GOOGLE_TOKEN_URL, data={
            "client_id": settings.gmail_client_id,
            "client_secret": settings.gmail_client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        })
        if token_response.is_error:
            raise HTTPException(502, "Google token refresh failed. Reconnect Gmail.")
        access_token = token_response.json().get("access_token")
        if not access_token:
            raise HTTPException(502, "Google did not return an access token.")
        headers = {"Authorization": f"Bearer {access_token}"}
        query = 'newer_than:30d -from:me {interview shortlisted "application received" "thank you for applying" "application update" recruiter}'
        listing = await client.get(f"{GMAIL_API}/messages", headers=headers, params={"q": query, "maxResults": 50})
        if listing.is_error:
            raise HTTPException(502, "Gmail HR replies could not be searched.")
        created = 0
        inspected = 0
        for item in listing.json().get("messages", []):
            message_id = item.get("id")
            if not message_id:
                continue
            if db.query(HRMessage).filter_by(user_id=user_id, gmail_message_id=message_id).first():
                continue
            response = await client.get(f"{GMAIL_API}/messages/{message_id}", headers=headers, params={"format": "full"})
            if response.is_error:
                continue
            data = response.json()
            payload = data.get("payload") or {}
            headers_list = payload.get("headers") or []
            subject = _header(headers_list, "Subject")
            sender = _header(headers_list, "From")
            body = message_text(payload)
            category = classify_hr_message(subject, body)
            inspected += 1
            if not category:
                continue
            internal_date = data.get("internalDate")
            received_at = datetime.fromtimestamp(int(internal_date) / 1000, tz=timezone.utc) if internal_date else None
            db.add(HRMessage(
                user_id=user_id,
                gmail_message_id=message_id,
                sender=sender[:255],
                subject=subject[:500],
                snippet=(body[:1500] or data.get("snippet", ""))[:1500],
                category=category,
                received_at=received_at,
            ))
            created += 1
        db.commit()
    return {"success": True, "emails_inspected": inspected, "new_hr_messages": created}
