from email.message import EmailMessage
import smtplib

from fastapi import HTTPException

from app.core.config import settings


def send_account_email(to_email: str, subject: str, body: str) -> None:
    required = (settings.smtp_host, settings.smtp_username, settings.smtp_password, settings.smtp_from_email)
    if not all(required):
        raise HTTPException(503, "Email delivery is not configured. Set SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD and SMTP_FROM_EMAIL.")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from_email
    message["To"] = to_email
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            server.starttls()
            server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(message)
    except Exception:
        raise HTTPException(502, "The account email could not be delivered. Check SMTP settings and try again.")
