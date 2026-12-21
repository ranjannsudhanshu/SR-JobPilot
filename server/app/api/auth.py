from datetime import datetime, timedelta, timezone
import logging
import time

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.user import User
from app.schemas.auth import RegisterRequest, LoginRequest, TokenResponse, RegistrationResponse
from app.core.config import settings
from app.core.security import hash_password, verify_password, create_access_token, decode_access_token
from app.services.account_email import send_account_email

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
logger = logging.getLogger("sr_jobpilot.auth")
bearer_scheme = HTTPBearer(auto_error=True)


def _purpose_token(user: User, purpose: str, minutes: int = 30) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user.id), "email": user.email, "purpose": purpose, "iat": now,
         "exp": now + timedelta(minutes=minutes)},
        settings.jwt_secret, algorithm=settings.jwt_algorithm,
    )


def _read_purpose_token(token: str, purpose: str) -> int:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        if payload.get("purpose") != purpose:
            raise ValueError("Wrong token purpose")
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
        raise HTTPException(400, "This link is invalid or has expired. Request a new one.")


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme), db: Session = Depends(get_db)):
    try:
        user_id = decode_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid or expired access token", headers={"WWW-Authenticate": "Bearer"})
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User account not available")
    return user


@router.post("/register", response_model=RegistrationResponse)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    email = str(data.email).strip().lower()
    admin_emails = {value.strip().lower() for value in settings.admin_emails.split(",") if value.strip()}
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(409, "An account with this email already exists")

    production_verification = settings.app_env.lower() == "production"
    if production_verification and not all((settings.smtp_host, settings.smtp_username, settings.smtp_password, settings.smtp_from_email)):
        raise HTTPException(503, "Sign-up is temporarily unavailable because email verification is not configured.")

    user = User(full_name=data.full_name.strip(), email=email,
                hashed_password=hash_password(data.password),
                email_verified=not production_verification,
                role="admin" if email in admin_emails else "user")
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")

    if production_verification:
        token = _purpose_token(user, "verify_email", 24 * 60)
        link = f"{settings.frontend_url.rstrip('/')}/?verify_token={token}"
        try:
            send_account_email(email, "Verify your SR JobPilot email",
                f"Hi {user.full_name},\n\nVerify your email to activate SR JobPilot:\n{link}\n\nThis link expires in 24 hours. If you did not create this account, ignore this email.")
        except HTTPException:
            db.delete(user)
            db.commit()
            raise
        return {"verification_required": True, "message": "Account created. Check your inbox for the verification link."}

    return {"access_token": create_access_token(user.id), "token_type": "bearer", "user": user}


@router.post("/verify-email")
def verify_email(data: dict, db: Session = Depends(get_db)):
    token = data.get("token", "")
    if not isinstance(token, str) or not token:
        raise HTTPException(400, "Verification token is required.")
    user_id = _read_purpose_token(token, "verify_email")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(400, "This account is unavailable.")
    user.email_verified = True
    db.commit()
    return {"message": "Email verified. You can now sign in."}


@router.post("/resend-verification")
def resend_verification(data: dict, db: Session = Depends(get_db)):
    email = str(data.get("email", "")).strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    # Generic response prevents account enumeration.
    if user and user.is_active and not user.email_verified:
        token = _purpose_token(user, "verify_email", 24 * 60)
        link = f"{settings.frontend_url.rstrip('/')}/?verify_token={token}"
        try:
            send_account_email(email, "Verify your SR JobPilot email", f"Verify your email using this link (expires in 24 hours):\n{link}")
        except HTTPException:
            logger.warning("Verification email delivery failed; returning generic response.")
    return {"message": "If the account needs verification, a new link has been sent."}


@router.post("/password-reset/request")
def request_password_reset(data: dict, db: Session = Depends(get_db)):
    email = str(data.get("email", "")).strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user and user.is_active:
        token = _purpose_token(user, "password_reset", 30)
        link = f"{settings.frontend_url.rstrip('/')}/?reset_token={token}"
        try:
            send_account_email(email, "Reset your SR JobPilot password",
                f"Hi {user.full_name},\n\nReset your password using this link (expires in 30 minutes):\n{link}\n\nIf you did not request this, ignore this email.")
        except HTTPException:
            logger.warning("Password-reset email delivery failed; returning generic response.")
    return {"message": "If an account exists for that email, password reset instructions have been sent."}


@router.post("/password-reset/confirm")
def confirm_password_reset(data: dict, db: Session = Depends(get_db)):
    token = data.get("token", "")
    password = data.get("new_password", "")
    if not isinstance(token, str) or not token:
        raise HTTPException(400, "Reset token is required.")
    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        raise HTTPException(422, "New password must be between 8 and 128 characters.")
    user_id = _read_purpose_token(token, "password_reset")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(400, "This account is unavailable.")
    user.hashed_password = hash_password(password)
    db.commit()
    return {"message": "Password updated. Sign in with your new password."}


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    email = str(data.email).strip().lower()
    started = time.monotonic()
    logger.info("Login diagnostic: database lookup started")
    user = db.scalar(select(User).where(User.email == email))
    logger.info("Login diagnostic: database lookup finished in %.2fs; user_found=%s", time.monotonic() - started, bool(user))
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(401, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(403, "This account is disabled")
    if not user.email_verified:
        raise HTTPException(403, "Please verify your email before signing in.")
    return {"access_token": create_access_token(user.id), "token_type": "bearer", "user": user}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "full_name": current_user.full_name,
            "email": current_user.email, "is_active": current_user.is_active,
            "email_verified": current_user.email_verified, "role": current_user.role, "created_at": current_user.created_at}
