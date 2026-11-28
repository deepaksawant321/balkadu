"""Unit tests for pure platform helpers (no database)."""

from __future__ import annotations

from datetime import date
from uuid import uuid4

import pytest
from pydantic import ValidationError

from balkadu.platform.ages import age_band_for, age_years, is_adult
from balkadu.platform.config import Settings
from balkadu.platform.kv import InMemoryKV
from balkadu.platform.logging import redact
from balkadu.platform.security import (
    constant_time_equal,
    hash_secret,
    new_otp_code,
    new_session_token,
    pseudonymous_ref,
    verify_secret,
)
from balkadu.platform.timeutil import add_years


class TestAges:
    # Birthday treated as the last day of the birth month (conservative).
    @pytest.mark.parametrize(
        ("by", "bm", "on", "expected"),
        [
            (2016, 11, date(2026, 11, 28), 9),  # same month: not yet 10
            (2016, 10, date(2026, 11, 28), 10),
            (2008, 11, date(2026, 11, 28), 17),  # turns 18 only after November ends
            (2008, 10, date(2026, 11, 28), 18),
            (2021, 12, date(2026, 11, 28), 4),
        ],
    )
    def test_age_years(self, by: int, bm: int, on: date, expected: int) -> None:
        assert age_years(by, bm, on) == expected

    @pytest.mark.parametrize(
        ("by", "bm", "band"),
        [
            (2022, 1, "under-5"),
            (2021, 10, "5-8"),
            (2017, 10, "9-12"),
            (2013, 10, "13-17"),
            (2008, 11, "13-17"),
            (2008, 10, "18+"),
        ],
    )
    def test_band_boundaries(self, by: int, bm: int, band: str) -> None:
        assert age_band_for(by, bm, date(2026, 11, 28)) == band

    def test_is_adult(self) -> None:
        assert is_adult(1990, 5, date(2026, 11, 28))
        assert not is_adult(2008, 11, date(2026, 11, 28))


class TestSecurity:
    def test_argon2_roundtrip(self) -> None:
        h = hash_secret("482915")
        assert h.startswith("$argon2id$")
        assert verify_secret(h, "482915")
        assert not verify_secret(h, "482916")
        assert not verify_secret("not-a-hash", "482915")

    def test_tokens_are_random_and_long(self) -> None:
        tokens = {new_session_token() for _ in range(100)}
        assert len(tokens) == 100
        assert all(len(t) >= 43 for t in tokens)

    def test_otp_format(self) -> None:
        for _ in range(200):
            code = new_otp_code()
            assert len(code) == 6 and code.isdigit()

    def test_pseudonymous_ref_is_stable_and_keyed(self) -> None:
        pid = uuid4()
        assert pseudonymous_ref("k1" * 16, "profile", pid) == pseudonymous_ref("k1" * 16, "profile", pid)
        assert pseudonymous_ref("k1" * 16, "profile", pid) != pseudonymous_ref("k2" * 16, "profile", pid)

    def test_constant_time_equal(self) -> None:
        assert constant_time_equal("abc", "abc")
        assert not constant_time_equal("abc", "abd")


class TestRedaction:
    def test_sensitive_keys_and_patterns(self) -> None:
        event = {
            "event": "x",
            "phone": "+919876543210",
            "otp_code": "123456",
            "detail": "call 9876543210 or mail a@b.co",
            "status": 200,
        }
        out = redact(None, "info", dict(event))
        assert out["phone"] == "[redacted]"
        assert out["otp_code"] == "[redacted]"
        assert "9876543210" not in out["detail"] and "a@b.co" not in out["detail"]
        assert out["status"] == 200


class TestInMemoryKV:
    async def test_set_get_incr_and_nx(self) -> None:
        kv = InMemoryKV()
        await kv.set("a", "1", 60)
        assert await kv.get("a") == "1"
        assert await kv.incr("n", 60) == 1
        assert await kv.incr("n", 60) == 2
        assert await kv.set_if_absent("x", "1", 60) is True
        assert await kv.set_if_absent("x", "1", 60) is False
        assert 0 < await kv.ttl("x") <= 60
        await kv.delete("a", "x")
        assert await kv.get("a") is None

    async def test_expiry(self) -> None:
        kv = InMemoryKV()
        await kv.set("a", "1", 0)
        assert await kv.get("a") is None


class TestConfig:
    def test_short_secret_rejected(self) -> None:
        with pytest.raises(ValidationError):
            Settings(otp_pepper="short")  # type: ignore[arg-type]

    def test_one_key_per_purpose(self) -> None:  # review F9
        same = "x" * 40
        with pytest.raises(ValidationError, match="must all differ"):
            Settings(otp_pepper=same, hash_key=same)  # type: ignore[arg-type]

    def test_current_ref_key_version_must_exist(self) -> None:
        with pytest.raises(ValidationError, match="no key"):
            Settings(ref_key_version=2)

    def test_ref_keys_are_versioned(self) -> None:
        s = Settings(ref_keys={1: "a" * 40, 2: "b" * 40}, ref_key_version=2)  # type: ignore[dict-item]
        assert s.ref_key() == (2, "b" * 40)
        assert s.ref_key(1) == (1, "a" * 40)

    def test_ref_keys_from_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("BALKADU_REF_KEYS", '{"1": "' + "a" * 40 + '", "3": "' + "c" * 40 + '"}')
        monkeypatch.setenv("BALKADU_REF_KEY_VERSION", "3")
        assert Settings().ref_key() == (3, "c" * 40)

    def test_production_guards(self) -> None:
        with pytest.raises(ValidationError) as exc:
            Settings(env="production")
        msg = str(exc.value)
        assert "REDIS_URL" in msg and "SMS provider" in msg and "consent method" in msg
        assert "TRUSTED_PROXY_HOPS" in msg
        assert "BALKADU_OTP_PEPPER" in msg and "BALKADU_HASH_KEY" in msg and "BALKADU_REF_KEYS[1]" in msg

    def test_development_defaults_ok(self) -> None:
        assert Settings(env="development").admin_api_enabled is False


class TestClientIp:
    """Review F2: only the entries our own proxies appended are trusted."""

    @staticmethod
    def _ip(hops: int, *forwarded: str, peer: str = "10.0.0.9") -> str:
        from starlette.requests import Request

        from balkadu.platform.http import client_ip

        headers = [(b"x-forwarded-for", v.encode()) for v in forwarded]
        req = Request({"type": "http", "headers": headers, "client": (peer, 1234)})
        return client_ip(req, Settings(env="test", trusted_proxy_hops=hops))

    def test_hops_zero_ignores_header(self) -> None:
        assert self._ip(0, "1.2.3.4") == "10.0.0.9"

    def test_gcp_load_balancer_format(self) -> None:
        # Load balancer appends "<client-ip>,<lb-ip>".
        assert self._ip(2, "203.0.113.7, 34.120.0.1") == "203.0.113.7"

    def test_spoofed_left_entries_are_ignored(self) -> None:
        assert self._ip(2, "6.6.6.6, 7.7.7.7, 203.0.113.7, 34.120.0.1") == "203.0.113.7"
        # Rotating the forged value does not change the IP the limiter sees.
        assert self._ip(2, "8.8.8.8, 203.0.113.7, 34.120.0.1") == "203.0.113.7"

    def test_multiple_headers_are_joined(self) -> None:
        assert self._ip(2, "6.6.6.6", "203.0.113.7, 34.120.0.1") == "203.0.113.7"

    def test_short_or_missing_header_falls_back_to_peer(self) -> None:
        assert self._ip(2, "203.0.113.7") == "10.0.0.9"
        assert self._ip(2) == "10.0.0.9"

    def test_malformed_entry_falls_back_to_peer(self) -> None:
        assert self._ip(2, "not-an-ip, 34.120.0.1") == "10.0.0.9"

    def test_ipv6_is_normalised(self) -> None:
        assert self._ip(2, "2001:DB8::0001, 34.120.0.1") == "2001:db8::1"


class TestAddYears:
    def test_leap_day_falls_back_to_28_february(self) -> None:  # review F7
        assert add_years(date(2028, 2, 29), 7) == date(2035, 2, 28)

    def test_leap_day_to_leap_year_kept(self) -> None:
        assert add_years(date(2028, 2, 29), 4) == date(2032, 2, 29)

    def test_ordinary_day(self) -> None:
        assert add_years(date(2026, 11, 29), 7) == date(2033, 11, 29)
