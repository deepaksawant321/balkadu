"""Integration tests: phone OTP signup/login, sessions, CSRF/origin protection."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import SIGNUP, csrf, login, post

pytestmark = pytest.mark.integration


async def _count(client: AsyncClient, sql: str) -> int:
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        return int((await s.execute(text(sql))).scalar_one())


async def test_signup_creates_account_and_session(client: AsyncClient, sms: CaptureSmsSender) -> None:
    r = await login(client, sms)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["isNew"] is True
    assert body["account"]["phoneMasked"] == "+91•••••210"
    assert client.cookies.get("__Host-bk_session") and client.cookies.get("__Host-bk_csrf")
    # cookie hardening
    set_cookie = ";".join(r.headers.get_list("set-cookie")).lower()
    assert "httponly" in set_cookie and "secure" in set_cookie and "samesite=lax" in set_cookie

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200 and me.json()["kind"] == "account"
    assert await _count(client, "SELECT count(*) FROM platform.audit_log WHERE action = 'account.created'") == 1


async def test_existing_account_logs_in_without_signup(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await login(client, sms)
    client.cookies.clear()
    r = await login(client, sms, signup=None)
    assert r.status_code == 200 and r.json()["isNew"] is False


async def test_unknown_number_needs_signup(client: AsyncClient, sms: CaptureSmsSender) -> None:
    r = await login(client, sms, signup=None)
    assert r.status_code == 404 and r.json()["code"] == "signup_required"


async def test_under_18_cannot_create_account(client: AsyncClient, sms: CaptureSmsSender) -> None:
    from balkadu.platform.timeutil import ist_today

    minor = {**SIGNUP, "birthYear": ist_today().year - 15}
    r = await login(client, sms, signup=minor)
    assert r.status_code == 403 and r.json()["code"] == "under_18"
    assert await _count(client, "SELECT count(*) FROM identity.accounts") == 0


async def test_terms_must_be_current(client: AsyncClient, sms: CaptureSmsSender) -> None:
    r = await login(client, sms, signup={**SIGNUP, "termsVersion": "2020-01"})
    assert r.status_code == 422 and r.json()["code"] == "terms_required"


async def test_invalid_phone_rejected(client: AsyncClient) -> None:
    r = await client.post("/api/v1/auth/otp/request", json={"phone": "+14155550123"})
    assert r.status_code == 422 and r.json()["code"] == "invalid_phone"


async def test_wrong_code_then_lockout(client: AsyncClient, sms: CaptureSmsSender) -> None:
    phone = "+919812345678"
    await client.post("/api/v1/auth/otp/request", json={"phone": phone})
    wrong = "000000" if sms.sent[phone] != "000000" else "111111"
    for _ in range(4):
        r = await client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": wrong, "signup": SIGNUP})
        assert r.status_code == 400 and r.json()["code"] == "otp_invalid"
    r = await client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": wrong, "signup": SIGNUP})
    assert r.status_code == 429 and r.json()["code"] == "otp_locked"
    assert int(r.headers["retry-after"]) > 0


async def test_validation_errors_do_not_echo_input(client: AsyncClient) -> None:
    r = await client.post("/api/v1/auth/otp/verify", json={"phone": "+919876543210", "code": "12ab"})
    assert r.status_code == 422
    assert "12ab" not in r.text


async def test_logout_requires_csrf_and_revokes(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await login(client, sms)
    r = await client.post("/api/v1/auth/logout")  # no CSRF header
    assert r.status_code == 403 and r.json()["code"] == "csrf_failed"
    r = await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "forged"})
    assert r.status_code == 403
    token = client.cookies.get("__Host-bk_session")
    r = await post(client, "/api/v1/auth/logout")
    assert r.status_code == 204
    # the old token no longer works even if replayed
    client.cookies.set("__Host-bk_session", token)
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_unsafe_requests_must_prove_same_origin(client: AsyncClient) -> None:
    """Review F10: login endpoints run before any CSRF cookie exists, so an unsafe request
    with no Origin, no Sec-Fetch-Site and no Referer is rejected rather than trusted."""
    url, body = "/api/v1/auth/otp/request", {"phone": "+919876543210"}
    del client.headers["Origin"]
    r = await client.post(url, json=body)
    assert r.status_code == 403 and r.json()["code"] == "bad_origin"
    r = await client.post(url, json=body, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    r = await client.post(url, json=body, headers={"Sec-Fetch-Site": "same-site"})
    assert r.status_code == 403
    r = await client.post(url, json=body, headers={"Referer": "https://evil.example/login"})
    assert r.status_code == 403
    r = await client.post(url, json=body, headers={"Origin": "null"})
    assert r.status_code == 403
    # Any one positive same-origin signal is enough.
    assert (await client.post(url, json=body, headers={"Sec-Fetch-Site": "same-origin"})).status_code == 202
    r = await client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+919876543211"},
        headers={"Referer": "https://localhost:3000/login?x=1"},
    )
    assert r.status_code == 202
    # Origin is decisive: a forged same-origin Sec-Fetch-Site does not rescue a foreign Origin.
    r = await client.post(url, json=body, headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "same-origin"})
    assert r.status_code == 403


async def test_safe_requests_need_no_origin(client: AsyncClient) -> None:
    del client.headers["Origin"]
    assert (await client.get("/api/health")).status_code == 200


async def test_cross_origin_writes_rejected(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await login(client, sms)
    r = await client.post("/api/v1/auth/logout", headers={**csrf(client), "Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["code"] == "bad_origin"


async def test_logout_all_revokes_every_session(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await login(client, sms)
    first = client.cookies.get("__Host-bk_session")
    client.cookies.clear()
    await login(client, sms, signup=None)
    r = await post(client, "/api/v1/auth/logout-all")
    assert r.status_code == 204
    client.cookies.set("__Host-bk_session", first)
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_security_headers(client: AsyncClient) -> None:
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["content-type"].startswith("application/problem+json")


async def test_session_token_is_stored_hashed(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await login(client, sms)
    token = client.cookies.get("__Host-bk_session")
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        raw = (await s.execute(text("SELECT token_sha256 FROM identity.sessions"))).scalar_one()
    assert token.encode() not in bytes(raw) and len(bytes(raw)) == 32
