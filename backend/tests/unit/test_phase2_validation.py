import pytest
from pydantic import ValidationError

from app.schemas.auth import LoginRequest, RegisterRequest, ResetPasswordRequest


def test_register_rejects_symbol_or_digit_only_name_and_company():
    with pytest.raises(ValidationError):
        RegisterRequest(name="*-+/&123", email="a@example.com", password="password123", company_name="Acme Corp")
    with pytest.raises(ValidationError):
        RegisterRequest(name="Jane Doe", email="a@example.com", password="password123", company_name="---***---")

    ok = RegisterRequest(name="Jane Doe", email="a@example.com", password="password123", company_name="Acme Corp")
    assert ok.name == "Jane Doe"
    assert ok.company_name == "Acme Corp"


def test_login_and_reset_password_reject_empty_fields():
    with pytest.raises(ValidationError):
        LoginRequest(email="a@example.com", password="")
    with pytest.raises(ValidationError):
        ResetPasswordRequest(token="", password="password123")
