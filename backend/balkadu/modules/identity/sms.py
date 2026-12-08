"""SMS delivery. Production needs a DLT-registered Indian SMS gateway adapter
(not yet implemented; config validation refuses console/capture in production)."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Protocol

import structlog

log = structlog.get_logger(__name__)


class SmsSender(Protocol):
    async def send_otp(self, phone_e164: str, otp_code: str, locale: str) -> None: ...


@dataclass
class ConsoleSmsSender:
    """Sends nothing. The log never holds the code; in development it is also
    printed to the terminal (without the phone number) so you can sign in."""

    show_code: bool = False

    async def send_otp(self, phone_e164: str, otp_code: str, locale: str) -> None:
        log.info("otp_sent_console", phone=phone_e164, otp_code=otp_code, locale=locale)
        if self.show_code:
            print(f"DEV OTP: {otp_code}", file=sys.stderr, flush=True)


@dataclass
class CaptureSmsSender:
    """Tests: keeps the last code per phone in memory."""

    sent: dict[str, str] = field(default_factory=dict)

    async def send_otp(self, phone_e164: str, otp_code: str, locale: str) -> None:
        self.sent[phone_e164] = otp_code


def build_sms_sender(provider: str, *, env: str) -> SmsSender:
    if provider == "capture":
        return CaptureSmsSender()
    return ConsoleSmsSender(show_code=env == "development")
