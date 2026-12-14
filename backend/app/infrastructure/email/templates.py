from html import escape
from typing import Any

from app.config.settings import settings


def _app_base_url() -> str:
    origins = [o.strip() for o in getattr(settings, "CORS_ORIGINS", "").split(",") if o.strip()]
    return origins[0].rstrip("/") if origins else "http://localhost:5173"


def password_reset_email(token: str, **_: Any) -> tuple[str, str]:
    base_url = _app_base_url()
    reset_url = f"{base_url}/reset-password?token={escape(token)}"
    subject = "Reset Your Password - ProposalCraft AI"
    html = (
        "<h2>Reset Your Password</h2>"
        "<p>We received a request to reset your password. Click the link below to proceed:</p>"
        f'<p><a href="{reset_url}">Reset Password</a></p>'
        f"<p>Token: <code>{escape(token)}</code></p>"
    )
    return subject, html


def email_verification_email(token: str, **_: Any) -> tuple[str, str]:
    base_url = _app_base_url()
    verify_url = f"{base_url}/verify-email?token={escape(token)}"
    subject = "Verify Your Email - ProposalCraft AI"
    html = (
        "<h2>Verify Your Email</h2>"
        "<p>Please verify your email address by clicking the link below:</p>"
        f'<p><a href="{verify_url}">Verify Email</a></p>'
        f"<p>Token: <code>{escape(token)}</code></p>"
    )
    return subject, html


def proposal_generated_email(name: str, proposal_id: str = "", **_: Any) -> tuple[str, str]:
    base_url = _app_base_url()
    safe_name = escape(name or "Untitled Proposal")
    url = f"{base_url}/proposals/{escape(proposal_id)}" if proposal_id else f"{base_url}/history"
    subject = f"Proposal Ready: {name or 'Untitled Proposal'}"
    html = (
        f"<h2>Proposal Generated</h2>"
        f"<p>Your proposal <strong>{safe_name}</strong> has been generated and is ready to review.</p>"
        f'<p><a href="{url}">View Proposal</a></p>'
    )
    return subject, html


def proposal_failed_email(name: str, error: str = "", proposal_id: str = "", **_: Any) -> tuple[str, str]:
    base_url = _app_base_url()
    safe_name = escape(name or "Untitled Proposal")
    safe_error = escape(error) if error else "An unexpected error occurred during generation."
    url = f"{base_url}/proposals/{escape(proposal_id)}" if proposal_id else f"{base_url}/history"
    subject = f"Proposal Generation Failed: {name or 'Untitled Proposal'}"
    html = (
        f"<h2>Proposal Generation Failed</h2>"
        f"<p>Generation failed for <strong>{safe_name}</strong>.</p>"
        f"<p>Details: {safe_error}</p>"
        f'<p><a href="{url}">View Proposal</a></p>'
    )
    return subject, html


def comment_added_email(name: str, author: str, proposal_id: str = "", **_: Any) -> tuple[str, str]:
    base_url = _app_base_url()
    safe_name = escape(name or "Untitled Proposal")
    safe_author = escape(author or "A teammate")
    url = f"{base_url}/proposals/{escape(proposal_id)}" if proposal_id else f"{base_url}/history"
    subject = f"New Comment on {name or 'Untitled Proposal'}"
    html = (
        f"<h2>New Comment Added</h2>"
        f"<p><strong>{safe_author}</strong> commented on <strong>{safe_name}</strong>.</p>"
        f'<p><a href="{url}">View Comment</a></p>'
    )
    return subject, html


def payment_failed_email(**_: Any) -> tuple[str, str]:
    base_url = _app_base_url()
    url = f"{base_url}/billing"
    subject = "Payment Failed - Action Required"
    html = (
        "<h2>Payment Failed</h2>"
        "<p>We were unable to process your latest subscription payment. Please update your payment method.</p>"
        f'<p><a href="{url}">Update Payment</a></p>'
    )
    return subject, html


def subscription_changed_email(plan: str, **_: Any) -> tuple[str, str]:
    base_url = _app_base_url()
    safe_plan = escape(plan or "Updated Plan")
    url = f"{base_url}/billing"
    subject = f"Subscription Updated: {plan or 'Updated Plan'}"
    html = (
        "<h2>Subscription Changed</h2>"
        f"<p>Your organization's subscription plan is now <strong>{safe_plan}</strong>.</p>"
        f'<p><a href="{url}">Manage Billing</a></p>'
    )
    return subject, html
