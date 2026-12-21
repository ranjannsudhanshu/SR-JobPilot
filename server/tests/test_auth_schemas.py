from types import SimpleNamespace

from pydantic import TypeAdapter

from app.schemas.auth import RegistrationResponse, TokenResponse, VerificationRequiredResponse


registration_adapter = TypeAdapter(RegistrationResponse)


def test_registration_response_accepts_email_verification_result():
    result = registration_adapter.validate_python({
        "verification_required": True,
        "message": "Account created. Check your inbox for the verification link.",
    })

    assert isinstance(result, VerificationRequiredResponse)
    assert result.verification_required is True


def test_registration_response_accepts_token_without_exposing_password_hash():
    user = SimpleNamespace(
        id=12,
        full_name="Test Candidate",
        email="candidate@example.com",
        is_active=True,
        email_verified=True,
        role="user",
        hashed_password="must-never-be-returned",
    )
    result = registration_adapter.validate_python({
        "access_token": "test-access-token",
        "token_type": "bearer",
        "user": user,
    })

    assert isinstance(result, TokenResponse)
    serialized = result.model_dump_json()
    assert "must-never-be-returned" not in serialized
    assert "hashed_password" not in serialized
