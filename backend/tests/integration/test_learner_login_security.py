"""Integration tests: learner-login brute-force defences (review F3)."""

from __future__ import annotations

import re

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import ist_today
from tests.integration.helpers import (
    DEVICE_COOKIE,
    child_payload,
    csrf,
    enrol_device,
    login,
    post,
    put,
    sign_out_keep_device,
)

pytestmark = pytest.mark.integration

PIN = "482915"
LOGIN = "/api/v1/auth/learner/login"


async def _scalar(client: AsyncClient, sql: str, **params: object) -> object:
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        return (await s.execute(text(sql), params)).scalar_one()


async def _pin_child(client: AsyncClient, sms: CaptureSmsSender, notice_id: str, phone: str = "+919876543210") -> dict:
    await login(client, sms, phone=phone)
    child = (await post(client, "/api/v1/profiles/children", child_payload(notice_id, accessMode="pin_login"))).json()
    r = await put(client, f"/api/v1/profiles/{child['id']}/credential", {"secret": PIN})
    assert r.status_code == 200, r.text
    return {"id": child["id"], "username": r.json()["username"]}


def _settings(client: AsyncClient):  # type: ignore[no-untyped-def]
    return client.app.state.settings  # type: ignore[attr-defined]


async def test_suggested_usernames_have_a_random_suffix(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await _pin_child(client, sms, notice_id)
    assert re.fullmatch(r"[A-Z][a-z]+[A-Z][a-z]+[2-9A-HJKMNP-Z]{4}", child["username"]), child["username"]


async def test_pin_needs_an_enrolled_device(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _pin_child(client, sms, notice_id)
    client.cookies.clear()
    r = await client.post(LOGIN, json={"username": child["username"], "secret": PIN})
    assert r.status_code == 403 and r.json()["code"] == "device_not_enrolled"
    # Same answer for a username that doesn't exist: nothing to enumerate.
    r = await client.post(LOGIN, json={"username": "NoSuchKid123", "secret": PIN})
    assert r.status_code == 403 and r.json()["code"] == "device_not_enrolled"
    # A forged device cookie is no better.
    client.cookies.set(DEVICE_COOKIE, "forged-token")
    r = await client.post(LOGIN, json={"username": child["username"], "secret": PIN})
    assert r.status_code == 403
    # Attempts without a device never touch the child's lockout counter.
    assert await _scalar(client, "SELECT failed_count FROM identity.learner_credentials") == 0


async def test_pin_on_another_familys_device_fails_without_locking_the_child(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await _pin_child(client, sms, notice_id)
    client.cookies.clear()
    await login(client, sms, phone="+919812345678")  # another parent
    await enrol_device(client)
    sign_out_keep_device(client)
    for _ in range(6):
        r = await client.post(LOGIN, json={"username": child["username"], "secret": PIN})  # even the right PIN
        assert r.status_code == 401 and r.json()["code"] == "login_failed"
    assert await _scalar(client, "SELECT failed_count FROM identity.learner_credentials") == 0
    assert await _scalar(client, "SELECT locked_until IS NULL FROM identity.learner_credentials") is True


async def test_revoked_device_stops_working(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _pin_child(client, sms, notice_id)
    device_id = await enrol_device(client)
    parent = dict(client.cookies)
    sign_out_keep_device(client)
    assert (await client.post(LOGIN, json={"username": child["username"], "secret": PIN})).status_code == 200

    client.cookies.clear()
    for k, v in parent.items():
        client.cookies.set(k, v)
    r = await client.delete(f"/api/v1/devices/{device_id}", headers=csrf(client))
    assert r.status_code == 204
    sign_out_keep_device(client)
    r = await client.post(LOGIN, json={"username": child["username"], "secret": PIN})
    assert r.status_code == 403 and r.json()["code"] == "device_not_enrolled"


async def test_device_management(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await login(client, sms)
    first = await enrol_device(client)
    assert await enrol_device(client) == first  # idempotent on the same device
    devices = (await client.get("/api/v1/devices")).json()
    assert [d["id"] for d in devices] == [first] and devices[0]["thisDevice"] is True
    token_hash = await _scalar(client, "SELECT encode(token_sha256, 'hex') FROM identity.enrolled_devices")
    assert client.cookies.get(DEVICE_COOKIE) not in str(token_hash)  # only the hash is stored

    client.cookies.clear()
    await login(client, sms, phone="+919812345678")
    r = await client.delete(f"/api/v1/devices/{first}", headers=csrf(client))
    assert r.status_code == 404  # other parents can't see or revoke it


async def test_per_ip_throttle_blocks_before_hashing(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await _pin_child(client, sms, notice_id)
    await enrol_device(client)
    sign_out_keep_device(client)
    _settings(client).learner_login_max_failures_per_ip = 3
    for name in ("GuessOne22", "GuessTwo22", "GuessThree2"):  # spread over many usernames
        assert (await client.post(LOGIN, json={"username": name, "secret": "111222"})).status_code == 401
    r = await client.post(LOGIN, json={"username": child["username"], "secret": PIN})
    assert r.status_code == 429 and r.json()["code"] == "login_rate_limited"
    assert int(r.headers["Retry-After"]) > 0


async def test_global_breaker_on_password_path(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await login(client, sms)
    teen = (
        await post(
            client,
            "/api/v1/profiles/children",
            child_payload(notice_id, birthYear=ist_today().year - 15, accessMode="teen_login", displayName="Isha"),
        )
    ).json()
    await put(client, f"/api/v1/profiles/{teen['id']}/credential", {"secret": "temp2026x", "username": "StarComet01"})
    client.cookies.clear()
    _settings(client).learner_login_max_failures_global_per_min = 2
    for _ in range(2):
        assert (await client.post(LOGIN, json={"username": "StarComet01", "secret": "wrong-pass1"})).status_code == 401
    r = await client.post(LOGIN, json={"username": "StarComet01", "secret": "temp2026x"})
    assert r.status_code == 429 and r.json()["code"] == "login_busy"


async def test_lockout_is_recorded_for_the_parent(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _pin_child(client, sms, notice_id)
    await enrol_device(client)
    sign_out_keep_device(client)
    for _ in range(5):
        await client.post(LOGIN, json={"username": child["username"], "secret": "000999"})
    r = await client.post(LOGIN, json={"username": child["username"], "secret": PIN})
    assert r.status_code == 429 and r.json()["code"] == "login_locked"
    count = await _scalar(
        client,
        "SELECT count(*) FROM platform.audit_log WHERE action = 'learner.login_locked' AND resource_ref = :p",
        p=child["id"],
    )
    assert count == 1
