"""Helpers for integration tests."""

from __future__ import annotations

from typing import Any

from httpx import AsyncClient, Response

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import ist_today

ORIGIN = "https://localhost:3000"  # the web app; every test client sends it (review F10)
SIGNUP = {"birthYear": 1990, "birthMonth": 5, "locale": "en", "acceptTerms": True, "termsVersion": "2026-11"}


def csrf(client: AsyncClient) -> dict[str, str]:
    token = client.cookies.get("__Host-bk_csrf")
    return {"X-CSRF-Token": token} if token else {}


async def login(
    client: AsyncClient, sms: CaptureSmsSender, phone: str = "+919876543210", signup: dict[str, Any] | None = SIGNUP
) -> Response:
    r = await client.post("/api/v1/auth/otp/request", json={"phone": phone})
    assert r.status_code == 202, r.text
    body: dict[str, Any] = {"phone": phone, "code": sms.sent[phone]}
    if signup is not None:
        body["signup"] = signup
    return await client.post("/api/v1/auth/otp/verify", json=body)


async def post(client: AsyncClient, url: str, json: Any = None) -> Response:
    return await client.post(url, json=json, headers=csrf(client))


async def put(client: AsyncClient, url: str, json: Any = None) -> Response:
    return await client.put(url, json=json, headers=csrf(client))


async def patch(client: AsyncClient, url: str, json: Any = None) -> Response:
    return await client.patch(url, json=json, headers=csrf(client))


async def delete(client: AsyncClient, url: str) -> Response:
    return await client.delete(url, headers=csrf(client))


def child_payload(notice_id: str, **overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "displayName": "Aarav",
        "birthYear": ist_today().year - 10,  # 9–12 band all year round
        "birthMonth": 1,
        "preferredLanguage": "mr",
        "accessMode": "child_mode",
        "classLevel": 5,
        "board": "mh_ssc",
        "consent": {"noticeId": notice_id, "purposes": ["learning_service", "parent_reports"], "declaration": True},
    }
    body.update(overrides)
    return body


DEVICE_COOKIE = "__Host-bk_device"


async def enrol_device(client: AsyncClient) -> str:
    """As the signed-in parent, approve this client as a PIN-login device (review F3)."""
    r = await client.post("/api/v1/devices", headers=csrf(client))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def sign_out_keep_device(client: AsyncClient) -> None:
    """Drop every cookie except the enrolled-device one, like a parent handing the tablet over."""
    device = client.cookies.get(DEVICE_COOKIE)
    client.cookies.clear()
    if device:
        client.cookies.set(DEVICE_COOKIE, device)
