import logging
from typing import Protocol

import httpx

from app.core.config import settings

logger = logging.getLogger("lingua.email")


class EmailProvider(Protocol):
    async def send(self, to: str, subject: str, html: str) -> None: ...


class ConsoleEmailProvider:
    """Локальная разработка: письмо выводится в консоль сервера."""

    async def send(self, to: str, subject: str, html: str) -> None:
        logger.info("\n--- EMAIL -----\nto: %s\nsubject: %s\n%s\n---------------", to, subject, html)


class ResendEmailProvider:
    """Продакшен: отправка через Resend API."""

    def __init__(self, api_key: str, from_email: str):
        self._api_key = api_key
        self._from = from_email

    async def send(self, to: str, subject: str, html: str) -> None:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": self._from,
                    "to": [to],
                    "subject": subject,
                    "html": html,
                },
                timeout=10.0,
            )
            if resp.status_code >= 400:
                logger.error("Resend API error: %s %s", resp.status_code, resp.text)


def get_email_provider() -> EmailProvider:
    if settings.email_provider == "console":
        return ConsoleEmailProvider()
    if settings.email_provider == "resend":
        if not settings.resend_api_key:
            raise RuntimeError("EMAIL_PROVIDER=resend requires RESEND_API_KEY")
        return ResendEmailProvider(settings.resend_api_key, settings.email_from)
    raise RuntimeError(f"Unknown email provider: {settings.email_provider}")


email_provider = get_email_provider()