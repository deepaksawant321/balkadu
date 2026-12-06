"""Email delivery. Production needs a real provider adapter (not yet implemented; config
validation refuses console/capture in production). Mirrors `identity/sms.py`."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import structlog

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str
    template: str
    locale: str


class EmailSender(Protocol):
    async def send(self, email: Email) -> str:
        """Send and return the provider's message id. Raise on failure."""
        ...


class ConsoleEmailSender:
    """Development only: logs that an email was sent, never its address or text."""

    async def send(self, email: Email) -> str:
        log.info("email_sent_console", template=email.template, locale=email.locale)
        return "console"


@dataclass
class CaptureEmailSender:
    """Tests: keeps what was sent, and can be told to fail."""

    sent: list[Email] = field(default_factory=list)
    fail: bool = False

    async def send(self, email: Email) -> str:
        if self.fail:
            raise RuntimeError("provider unavailable")
        self.sent.append(email)
        return f"capture-{len(self.sent)}"


def build_email_sender(provider: str) -> EmailSender:
    return CaptureEmailSender() if provider == "capture" else ConsoleEmailSender()
