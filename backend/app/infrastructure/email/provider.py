import logging
from typing import Any

from app.config.settings import settings

logger = logging.getLogger("proposalcraft.email")


class ConsoleEmailProvider:
    """Development email provider that logs outgoing emails instead of sending."""

    async def send(self, to: str, subject: str, html: str) -> bool:
        logger.info("Console email -> to=%s subject=%r len=%d", to, subject, len(html))
        return True


class SendGridEmailProvider:
    """SendGrid-backed email provider."""

    def __init__(self) -> None:
        self._client: Any = None

    def _get_client(self):
        if self._client is False:
            return None
        if self._client is not None:
            return self._client
        api_key = getattr(settings, "SENDGRID_API_KEY", "")
        if not api_key:
            self._client = False
            return None
        from sendgrid import SendGridAPIClient

        self._client = SendGridAPIClient(api_key)
        return self._client

    async def send(self, to: str, subject: str, html: str) -> bool:
        client = self._get_client()
        if not client:
            return False
        try:
            from sendgrid.helpers.mail import Mail

            message = Mail(
                from_email=settings.FROM_EMAIL,
                to_emails=to,
                subject=subject,
                html_content=html,
            )
            response = client.send(message)
            status_code = getattr(response, "status_code", 0)
            if 200 <= status_code < 300:
                return True
            logger.warning("SendGrid returned non-2xx status %s", status_code)
            return False
        except Exception as e:
            logger.error("SendGrid send failed: %s", e)
            return False


def get_email_provider() -> ConsoleEmailProvider | SendGridEmailProvider:
    if getattr(settings, "SENDGRID_API_KEY", ""):
        return SendGridEmailProvider()
    return ConsoleEmailProvider()


email_provider = get_email_provider()
