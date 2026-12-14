import asyncio
import pytest
from unittest.mock import patch, MagicMock

from app.infrastructure.email.provider import (
    ConsoleEmailProvider,
    SendGridEmailProvider,
    get_email_provider,
)
from app.infrastructure.email.templates import (
    password_reset_email,
    email_verification_email,
    proposal_generated_email,
    proposal_failed_email,
    comment_added_email,
    payment_failed_email,
    subscription_changed_email,
)


def run(coro):
    return asyncio.run(coro)


class TestConsoleEmailProvider:
    async def _test_send(self):
        provider = ConsoleEmailProvider()
        result = await provider.send("user@test.com", "Test Subject", "<p>Hello</p>")
        assert result is True

    def test_send(self):
        run(self._test_send())


class TestSendGridEmailProvider:
    def test_sendgrid_not_configured_returns_false(self):
        provider = SendGridEmailProvider()
        provider._client = False
        result = run(provider.send("user@test.com", "Test", "<p>Hello</p>"))
        assert result is False

    def test_sendgrid_success(self):
        provider = SendGridEmailProvider()
        mock_response = MagicMock()
        mock_response.status_code = 202
        mock_response.body = b""
        mock_client = MagicMock()
        mock_client.send.return_value = mock_response
        provider._client = mock_client

        with patch("app.infrastructure.email.provider.settings") as mock_settings:
            mock_settings.FROM_EMAIL = "test@example.com"
            result = run(provider.send("user@test.com", "Test", "<p>Hello</p>"))
        assert result is True
        mock_client.send.assert_called_once()

    def test_sendgrid_failure_status(self):
        provider = SendGridEmailProvider()
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.body = b"error"
        mock_client = MagicMock()
        mock_client.send.return_value = mock_response
        provider._client = mock_client

        with patch("app.infrastructure.email.provider.settings") as mock_settings:
            mock_settings.FROM_EMAIL = "test@example.com"
            result = run(provider.send("user@test.com", "Test", "<p>Hello</p>"))
        assert result is False

    def test_sendgrid_exception(self):
        provider = SendGridEmailProvider()
        mock_client = MagicMock()
        mock_client.send.side_effect = Exception("network error")
        provider._client = mock_client

        with patch("app.infrastructure.email.provider.settings") as mock_settings:
            mock_settings.FROM_EMAIL = "test@example.com"
            result = run(provider.send("user@test.com", "Test", "<p>Hello</p>"))
        assert result is False


class TestGetEmailProvider:
    def test_console_when_no_api_key(self):
        with patch("app.infrastructure.email.provider.settings") as mock_settings:
            mock_settings.SENDGRID_API_KEY = ""
            provider = get_email_provider()
            assert isinstance(provider, ConsoleEmailProvider)

    def test_sendgrid_when_api_key_set(self):
        with patch("app.infrastructure.email.provider.settings") as mock_settings:
            mock_settings.SENDGRID_API_KEY = "sg.test123"
            provider = get_email_provider()
            assert isinstance(provider, SendGridEmailProvider)


class TestEmailTemplates:
    def test_password_reset_email(self):
        subject, html = password_reset_email("test-token-123")
        assert "Reset Your Password" in subject
        assert "test-token-123" in html
        assert "reset-password" in html

    def test_email_verification_email(self):
        subject, html = email_verification_email("verify-token-456")
        assert "Verify Your Email" in subject
        assert "verify-token-456" in html
        assert "verify-email" in html

    def test_proposal_generated_email(self):
        subject, html = proposal_generated_email("My Proposal")
        assert "My Proposal" in subject
        assert "My Proposal" in html
        assert "View Proposal" in html

    def test_proposal_failed_email(self):
        subject, html = proposal_failed_email("My Proposal", "LLM timeout")
        assert "Failed" in subject
        assert "My Proposal" in html
        assert "LLM timeout" in html

    def test_proposal_failed_email_no_error(self):
        subject, html = proposal_failed_email("My Proposal")
        assert "Failed" in subject
        assert "My Proposal" in html

    def test_comment_added_email(self):
        subject, html = comment_added_email("My Proposal", "Alice")
        assert "My Proposal" in subject
        assert "Alice" in html
        assert "View Comment" in html

    def test_payment_failed_email(self):
        subject, html = payment_failed_email()
        assert "Payment Failed" in subject
        assert "Update Payment" in html

    def test_subscription_changed_email(self):
        subject, html = subscription_changed_email("Enterprise")
        assert "Enterprise" in subject
        assert "Enterprise" in html

    def test_all_templates_return_tuple(self):
        for fn, args in [
            (password_reset_email, ("tok",)),
            (email_verification_email, ("tok",)),
            (proposal_generated_email, ("name",)),
            (proposal_failed_email, ("name", "err")),
            (comment_added_email, ("name", "author")),
            (payment_failed_email, ()),
            (subscription_changed_email, ("plan",)),
        ]:
            result = fn(*args)
            assert isinstance(result, tuple)
            assert len(result) == 2
            subject, html = result
            assert isinstance(subject, str)
            assert isinstance(html, str)
            assert len(subject) > 0
            assert len(html) > 0
