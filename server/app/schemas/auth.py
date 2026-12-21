
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    is_active: bool
    email_verified: bool = True
    role: str = "user"

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class VerificationRequiredResponse(BaseModel):
    verification_required: bool = True
    message: str


RegistrationResponse = TokenResponse | VerificationRequiredResponse


class ProfileUpdate(BaseModel):
    headline: str | None = Field(default=None, max_length=250)
    education: str | None = None
    skills: str | None = None
    experience: str | None = None
    projects: str | None = None
    preferred_location: str | None = Field(default=None, max_length=150)
    preferred_job_type: str | None = Field(default=None, max_length=100)


class ProfileResponse(ProfileUpdate):
    id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)
