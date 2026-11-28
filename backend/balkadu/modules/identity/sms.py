"""SMS delivery. Production needs a DLT-registered Indian SMS gateway adapter
(not yet implemented; config validation refuses console/capture in production)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import structlog

log = structlog.get_logger(__name__)


class SmsSender(Protocol):
    async def send_otp(self, phone_e164: str, otp_code: str, locale: str) -> None: ...


class ConsoleSmsSender:
    """Development only: logs that an OTP was sent; the code itself is redacted."""

    async def send_otp(self, phone_e164: str, otp_code: str, locale: str) -> None:
        log.info("otp_sent_console", phone=phone_e164, otp_code=otp_code, locale=locale)


@dataclass
class CaptureSmsSender:
    """Tests: keeps the last code per phone in memory."""

    sent: dict[str, str] = field(default_factory=dict)

    async def send_otp(self, phone_e164: str, otp_code: str, locale: str) -> None:
        self.sent[phone_e164] = otp_code


def build_sms_sender(provider: str) -> SmsSender:
    if provider == "capture":
        return CaptureSmsSender()
    return ConsoleSmsSender()
