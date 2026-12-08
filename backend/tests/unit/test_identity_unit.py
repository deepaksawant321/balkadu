"""Unit tests for identity logic that needs no database: phone normalisation and OTP."""

from __future__ import annotations

import pytest

from balkadu.modules.family.policy import (
    BAND_CAPS,
    DEFAULT_CONTROLS,
    ai_free_text_allowed,
    validate_controls,
    validate_secret_for_kind,
)
from balkadu.modules.identity.service import InvalidPhone, OtpService, OtpUnavailable, mask_phone, normalise_phone
from balkadu.modules.identity.sms import CaptureSmsSender, build_sms_sender
from balkadu.platform.config import Settings
from balkadu.platform.errors import AppError, TooManyRequests
from balkadu.platform.kv import InMemoryKV


@pytest.mark.parametrize("raw", ["9876543210", "+91 98765 43210", "098765-43210", "+919876543210"])
def test_normalise_phone(raw: str) -> None:
    assert normalise_phone(raw) == "+919876543210"


@pytest.mark.parametrize("raw", ["12345", "+14155550123", "5876543210", "abcdefghij", "+91 11 2345 6789"])
def test_reject_invalid_phone(raw: str) -> None:
    with pytest.raises(InvalidPhone):
        normalise_phone(raw)


def test_mask_phone() -> None:
    assert mask_phone("+919876543210") == "+91•••••210"
    assert mask_phone(None) is None


def _otp() -> tuple[OtpService, CaptureSmsSender]:
    sms = CaptureSmsSender()
    return OtpService(Settings(env="test"), InMemoryKV(), sms), sms


class TestOtp:
    async def test_request_and_verify(self) -> None:
        otp, sms = _otp()
        await otp.request("+919876543210", "1.1.1.1")
        await otp.verify("+919876543210", sms.sent["+919876543210"])

    async def test_code_is_single_use(self) -> None:
        otp, sms = _otp()
        await otp.request("+919876543210", "1.1.1.1")
        code = sms.sent["+919876543210"]
        await otp.verify("+919876543210", code)
        with pytest.raises(AppError) as exc:
            await otp.verify("+919876543210", code)
        assert exc.value.code == "otp_invalid"

    async def test_resend_cooldown(self) -> None:
        otp, _ = _otp()
        await otp.request("+919876543210", "1.1.1.1")
        with pytest.raises(TooManyRequests) as exc:
            await otp.request("+919876543210", "1.1.1.1")
        assert exc.value.code == "otp_cooldown"

    async def test_lockout_after_max_attempts(self) -> None:
        otp, sms = _otp()
        await otp.request("+919876543210", "1.1.1.1")
        good = sms.sent["+919876543210"]
        wrong = "000000" if good != "000000" else "111111"
        for i in range(4):
            with pytest.raises(AppError) as exc:
                await otp.verify("+919876543210", wrong)
            assert exc.value.extra["attemptsLeft"] == 4 - i
        with pytest.raises(TooManyRequests):
            await otp.verify("+919876543210", wrong)
        with pytest.raises(TooManyRequests):  # even the right code is refused while locked
            await otp.verify("+919876543210", good)

    async def test_hourly_limit(self) -> None:
        otp, _ = _otp()
        otp.s.otp_resend_cooldown_s = 0
        for _ in range(5):
            await otp.request("+919876543210", "1.1.1.1")
            await otp.kv.delete(f"otp:cd:{otp._pk('+919876543210')}")
        with pytest.raises(TooManyRequests) as exc:
            await otp.request("+919876543210", "1.1.1.1")
        assert exc.value.code == "otp_rate_limited"


class TestPolicy:
    @pytest.mark.parametrize(
        ("kind", "secret", "problem"),
        [
            ("pin", "482915", None),
            ("pin", "12345", "pin_format"),
            ("pin", "111111", "pin_too_simple"),
            ("pin", "123456", "pin_too_simple"),
            ("password", "short1", "password_too_short"),
            ("password", "abcdefgh", "password_too_simple"),
            ("password", "mango42river", None),
        ],
    )
    def test_secret_rules(self, kind: str, secret: str, problem: str | None) -> None:
        assert validate_secret_for_kind(kind, secret) == problem

    def test_little_learners_get_no_ai(self) -> None:
        d = DEFAULT_CONTROLS["5-8"]
        assert d.ai_followups_per_day == 0 and not d.generations_enabled

    @pytest.mark.parametrize("band", ["5-8", "9-12"])
    def test_under_13s_get_no_ai_free_text(self, band: str) -> None:
        """Review F5 / D-012: defaults, caps and the policy check all agree."""
        d, cap = DEFAULT_CONTROLS[band], BAND_CAPS[band]
        assert d.ai_followups_per_day == 0 and not d.generations_enabled and d.generations_per_day == 0
        assert cap.max_followups_per_day == 0 and not cap.generations_allowed
        assert not ai_free_text_allowed(band)

    def test_teens_keep_ai_within_caps(self) -> None:
        d, cap = DEFAULT_CONTROLS["13-17"], BAND_CAPS["13-17"]
        assert ai_free_text_allowed("13-17") and ai_free_text_allowed("18+")
        assert d.ai_followups_per_day <= cap.max_followups_per_day
        assert d.generations_per_day <= cap.max_generations_per_day

    @pytest.mark.parametrize("band", ["5-8", "9-12", "13-17"])
    def test_every_default_passes_its_own_caps(self, band: str) -> None:
        """Review F11: defaults and caps live in one module and must agree."""
        d = DEFAULT_CONTROLS[band]
        assert (
            validate_controls(
                band,
                daily_time_limit_min=d.daily_time_limit_min,
                ai_followups_per_day=d.ai_followups_per_day,
                generations_enabled=d.generations_enabled,
                generations_per_day=d.generations_per_day,
            )
            is None
        )

    @pytest.mark.parametrize(
        ("band", "change", "problem"),
        [
            ("9-12", {"ai_followups_per_day": 1}, "followups_over_cap"),
            ("9-12", {"generations_enabled": True}, "generations_not_allowed"),
            ("5-8", {"daily_time_limit_min": None}, "time_limit_required"),
            ("5-8", {"daily_time_limit_min": 120}, "time_limit_out_of_range"),
            ("9-12", {"daily_time_limit_min": 10}, "time_limit_out_of_range"),
            ("13-17", {"ai_followups_per_day": 16}, "followups_over_cap"),
            ("13-17", {"generations_per_day": 6}, "generations_over_cap"),
            ("13-17", {"ai_followups_per_day": -1}, "followups_over_cap"),
            ("13-17", {"daily_time_limit_min": None}, None),
            ("13-17", {"ai_followups_per_day": 15, "generations_per_day": 5}, None),
        ],
    )
    def test_caps_enforced(self, band: str, change: dict, problem: str | None) -> None:
        d = DEFAULT_CONTROLS[band]
        values = {
            "daily_time_limit_min": d.daily_time_limit_min,
            "ai_followups_per_day": d.ai_followups_per_day,
            "generations_enabled": d.generations_enabled,
            "generations_per_day": d.generations_per_day,
        } | change
        assert validate_controls(band, **values) == problem


async def test_global_daily_sms_budget_stops_sending() -> None:
    """Review F2: a cap across all phones and IPs bounds the SMS bill."""
    sms = CaptureSmsSender()
    otp = OtpService(Settings(env="test", otp_max_sms_per_day=2, otp_resend_cooldown_s=0), InMemoryKV(), sms)
    await otp.request("+919876543210", "1.1.1.1")
    await otp.request("+919876543211", "2.2.2.2")
    with pytest.raises(OtpUnavailable) as exc:
        await otp.request("+919876543212", "3.3.3.3")
    assert exc.value.status == 503
    assert "+919876543212" not in sms.sent


async def test_console_sms_shows_the_code_in_development(capsys: pytest.CaptureFixture[str]) -> None:
    await build_sms_sender("console", env="development").send_otp("+919876543210", "482915", "en")
    err = capsys.readouterr().err
    assert "DEV OTP: 482915" in err
    assert "9876543210" not in err


@pytest.mark.parametrize("env", ["test", "production"])
async def test_console_sms_hides_the_code_elsewhere(env: str, capsys: pytest.CaptureFixture[str]) -> None:
    await build_sms_sender("console", env=env).send_otp("+919876543210", "482915", "en")
    out, err = capsys.readouterr()
    assert "DEV OTP" not in out + err  # the log line is redacted by the app's logging setup
