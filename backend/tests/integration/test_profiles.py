"""Integration tests: learner profiles, parental consent, child mode, learner logins, deletion."""

from __future__ import annotations

from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import ist_today
from tests.integration.helpers import (
    child_payload,
    delete,
    enrol_device,
    login,
    patch,
    post,
    put,
    sign_out_keep_device,
)

pytestmark = pytest.mark.integration


async def _scalar(client: AsyncClient, sql: str, **params: object) -> object:
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        return (await s.execute(text(sql), params)).scalar_one()


async def _parent_with_child(client: AsyncClient, sms: CaptureSmsSender, notice_id: str, **child: object) -> dict:
    await login(client, sms)
    r = await post(client, "/api/v1/profiles/children", child_payload(notice_id, **child))
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------- creation & consent
async def test_consent_refs_use_the_versioned_reference_key(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """Review F9: references are made with the reference key (not the OTP or hashing key)
    and record which key version made them."""
    from uuid import UUID

    from balkadu.platform.security import pseudonymous_ref

    child = await _parent_with_child(client, sms, notice_id)
    version, key = client.app.state.settings.ref_key()  # type: ignore[attr-defined]
    stored = await _scalar(
        client, "SELECT ref_key_version FROM family.consent_records WHERE profile_id = :p", p=child["id"]
    )
    ref = await _scalar(client, "SELECT subject_ref FROM family.consent_records WHERE profile_id = :p", p=child["id"])
    assert stored == version == 1
    assert bytes(ref) == pseudonymous_ref(key, "profile", UUID(child["id"]))


async def test_child_created_on_leap_day(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review F7: consent retention used date.replace(year=...), which raised on 29 February."""
    monkeypatch.setattr("balkadu.modules.family.service.ist_today", lambda: date(2028, 2, 29))
    child = await _parent_with_child(client, sms, notice_id, birthYear=2017, birthMonth=1)
    retain = await _scalar(
        client, "SELECT retain_until FROM family.consent_records WHERE profile_id = :p", p=child["id"]
    )
    assert retain == date(2035, 2, 28)


async def test_self_profile(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await login(client, sms)
    r = await post(client, "/api/v1/profiles/self", {"displayName": "Priya", "interests": ["Cooking", "cooking"]})
    assert r.status_code == 201, r.text
    assert r.json()["band"] == "18+" and r.json()["interests"] == ["cooking"]
    r = await post(client, "/api/v1/profiles/self", {"displayName": "Priya"})
    assert r.status_code == 409 and r.json()["code"] == "self_profile_exists"


async def test_child_with_consent(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    assert child["band"] == "9-12" and child["status"] == "active"
    assert child["controls"] == {
        "dailyTimeLimitMin": 60,
        "aiFollowupsPerDay": 0,  # under-13s: reviewed library only, no AI free text (D-012)
        "generationsEnabled": False,
        "generationsPerDay": 0,
        "blockedCategories": [],
        "conversationReview": False,
        "weeklyEmail": True,
    }
    purposes = await _scalar(client, "SELECT purposes FROM family.consent_records WHERE profile_id = :p", p=child["id"])
    assert sorted(purposes) == ["learning_service", "parent_reports"]
    assert (
        await _scalar(
            client, "SELECT count(*) FROM family.guardianships WHERE profile_id = :p AND is_primary", p=child["id"]
        )
        == 1
    )
    assert await _scalar(client, "SELECT count(*) FROM platform.audit_log WHERE action = 'consent.granted'") == 1


async def test_little_learner_defaults(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id, birthYear=ist_today().year - 7)
    assert child["band"] == "5-8"
    assert child["controls"]["aiFollowupsPerDay"] == 0 and child["controls"]["generationsEnabled"] is False


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"birthYear": ist_today().year - 3}, "too_young"),
        ({"birthYear": ist_today().year - 25}, "is_adult"),
        ({"birthYear": ist_today().year - 7, "accessMode": "pin_login"}, "access_mode_not_allowed"),
        ({"accessMode": "teen_login"}, "access_mode_not_allowed"),
    ],
)
async def test_child_age_and_access_rules(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, overrides: dict, code: str
) -> None:
    await login(client, sms)
    r = await post(client, "/api/v1/profiles/children", child_payload(notice_id, **overrides))
    assert r.status_code == 422 and r.json()["code"] == code


async def test_required_consent_purposes(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await login(client, sms)
    body = child_payload(notice_id)
    body["consent"]["purposes"] = ["learning_service", "aggregate_improvement"]
    r = await post(client, "/api/v1/profiles/children", body)
    assert r.status_code == 422 and r.json()["code"] == "consent_purposes_required"


async def test_without_declaration_profile_stays_pending(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    await login(client, sms)
    body = child_payload(notice_id)
    body["consent"]["declaration"] = False
    r = await post(client, "/api/v1/profiles/children", body)
    assert r.status_code == 201 and r.json()["status"] == "pending_consent"
    assert await _scalar(client, "SELECT count(*) FROM family.consent_records") == 0
    await put(client, "/api/v1/account/pin", {"pin": "4829"})
    r = await post(client, "/api/v1/session/active-profile", {"profileId": r.json()["id"], "childMode": True})
    assert r.status_code == 403 and r.json()["code"] == "profile_unavailable"


async def test_child_limit(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await login(client, sms)
    for i in range(6):
        r = await post(client, "/api/v1/profiles/children", child_payload(notice_id, displayName=f"Kid{i}"))
        assert r.status_code == 201
    r = await post(client, "/api/v1/profiles/children", child_payload(notice_id, displayName="Kid7"))
    assert r.status_code == 409 and r.json()["code"] == "child_limit_reached"


async def test_other_parents_cannot_see_child(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    client.cookies.clear()
    await login(client, sms, phone="+919811111111")
    assert (await client.get(f"/api/v1/profiles/{child['id']}")).status_code == 404
    assert (await client.get("/api/v1/profiles")).json() == []
    r = await patch(client, f"/api/v1/profiles/{child['id']}", {"displayName": "Hacked"})
    assert r.status_code == 404


async def test_update_profile(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    r = await patch(client, f"/api/v1/profiles/{child['id']}", {"displayName": "Aaru", "classLevel": 6})
    assert r.status_code == 200 and r.json()["displayName"] == "Aaru" and r.json()["classLevel"] == 6
    r = await patch(client, f"/api/v1/profiles/{child['id']}", {"birthYear": 2000})
    assert r.status_code == 422  # birth date is not editable here (unknown field)


# ---------------------------------------------------------------- child mode
async def test_child_mode_lock_and_exit(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    r = await post(client, "/api/v1/session/active-profile", {"profileId": child["id"], "childMode": True})
    assert r.status_code == 409 and r.json()["code"] == "pin_not_set"
    assert (await put(client, "/api/v1/account/pin", {"pin": "4829"})).status_code == 204
    r = await post(client, "/api/v1/session/active-profile", {"profileId": child["id"], "childMode": False})
    assert r.status_code == 422 and r.json()["code"] == "child_mode_required"
    assert (
        await post(client, "/api/v1/session/active-profile", {"profileId": child["id"], "childMode": True})
    ).status_code == 204

    # parent-only actions are blocked in child mode
    r = await post(client, "/api/v1/profiles/children", child_payload(notice_id, displayName="Sneaky"))
    assert r.status_code == 403 and r.json()["code"] == "child_mode_active"
    r = await put(client, "/api/v1/account/pin", {"pin": "1111"})
    assert r.status_code == 403
    profiles = (await client.get("/api/v1/profiles")).json()
    assert [p["id"] for p in profiles] == [child["id"]] and profiles[0]["controls"] is None

    r = await post(client, "/api/v1/session/exit-child-mode", {"pin": "0000"})
    assert r.status_code == 400 and r.json()["attemptsLeft"] == 4
    assert (await post(client, "/api/v1/session/exit-child-mode", {"pin": "4829"})).status_code == 204
    me = (await client.get("/api/v1/auth/me")).json()
    assert me["childMode"] is False and me["activeProfileId"] is None


async def test_parent_pin_lockout(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    await put(client, "/api/v1/account/pin", {"pin": "4829"})
    await post(client, "/api/v1/session/active-profile", {"profileId": child["id"], "childMode": True})
    for _ in range(4):
        assert (await post(client, "/api/v1/session/exit-child-mode", {"pin": "0000"})).status_code == 400
    r = await post(client, "/api/v1/session/exit-child-mode", {"pin": "0000"})
    assert r.status_code == 429 and r.json()["code"] == "pin_locked"
    r = await post(client, "/api/v1/session/exit-child-mode", {"pin": "4829"})
    assert r.status_code == 429  # locked even with the right PIN


# ---------------------------------------------------------------- learner logins
async def test_pin_login_for_explorer(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id, accessMode="pin_login")
    r = await put(client, f"/api/v1/profiles/{child['id']}/credential", {"secret": "123456"})
    assert r.status_code == 422 and r.json()["code"] == "pin_too_simple"
    r = await put(client, f"/api/v1/profiles/{child['id']}/credential", {"secret": "482915"})
    assert r.status_code == 200 and r.json()["kind"] == "pin"
    username = r.json()["username"]
    assert "aarav" not in username.lower()
    await enrol_device(client)

    sign_out_keep_device(client)
    r = await client.post("/api/v1/auth/learner/login", json={"username": username, "secret": "999999"})
    assert r.status_code == 401 and r.json()["code"] == "login_failed"
    r = await client.post("/api/v1/auth/learner/login", json={"username": "NoSuchKid123", "secret": "482915"})
    assert r.status_code == 401 and r.json()["code"] == "login_failed"  # same error: no enumeration
    r = await client.post("/api/v1/auth/learner/login", json={"username": username.lower(), "secret": "482915"})
    assert r.status_code == 200 and r.json()["mustChangePassword"] is False
    me = (await client.get("/api/v1/auth/me")).json()
    assert me["kind"] == "learner" and me["learnerProfileId"] == child["id"]

    # a learner session sees only itself and cannot manage anything
    assert [p["id"] for p in (await client.get("/api/v1/profiles")).json()] == [child["id"]]
    r = await patch(client, f"/api/v1/profiles/{child['id']}", {"displayName": "Boss"})
    assert r.status_code == 403 and r.json()["code"] == "account_required"


async def test_learner_login_lockout(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id, accessMode="pin_login")
    username = (await put(client, f"/api/v1/profiles/{child['id']}/credential", {"secret": "482915"})).json()[
        "username"
    ]
    await enrol_device(client)
    sign_out_keep_device(client)
    for _ in range(5):
        await client.post("/api/v1/auth/learner/login", json={"username": username, "secret": "000999"})
    r = await client.post("/api/v1/auth/learner/login", json={"username": username, "secret": "482915"})
    assert r.status_code == 429 and r.json()["code"] == "login_locked"


async def test_teen_password_must_change(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(
        client, sms, notice_id, birthYear=ist_today().year - 15, accessMode="teen_login", displayName="Isha"
    )
    assert child["band"] == "13-17"
    r = await put(
        client, f"/api/v1/profiles/{child['id']}/credential", {"secret": "temp2026x", "username": "StarIsha01"}
    )
    assert r.status_code == 422 and r.json()["code"] == "username_contains_name"
    r = await put(
        client, f"/api/v1/profiles/{child['id']}/credential", {"secret": "temp2026x", "username": "StarComet01"}
    )
    assert r.status_code == 200 and r.json()["kind"] == "password"
    client.cookies.clear()
    r = await client.post("/api/v1/auth/learner/login", json={"username": "StarComet01", "secret": "temp2026x"})
    assert r.status_code == 200 and r.json()["mustChangePassword"] is True
    r = await post(client, "/api/v1/auth/learner/password", {"current": "temp2026x", "new": "mango42river"})
    assert r.status_code == 204
    client.cookies.clear()
    r = await client.post("/api/v1/auth/learner/login", json={"username": "StarComet01", "secret": "mango42river"})
    assert r.status_code == 200 and r.json()["mustChangePassword"] is False


async def test_child_mode_profiles_cannot_get_credentials(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    r = await put(client, f"/api/v1/profiles/{child['id']}/credential", {"secret": "482915"})
    assert r.status_code == 409 and r.json()["code"] == "access_mode_mismatch"


# ---------------------------------------------------------------- deletion & consent withdrawal
async def test_delete_and_cancel(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    r = await delete(client, f"/api/v1/profiles/{child['id']}")
    assert r.status_code == 202 and r.json()["subjectId"] == child["id"]
    assert (await client.get(f"/api/v1/profiles/{child['id']}")).json()["status"] == "pending_deletion"
    assert await _scalar(client, "SELECT count(*) FROM platform.deletion_requests WHERE status = 'scheduled'") == 1
    r = await post(client, f"/api/v1/profiles/{child['id']}/deletion/cancel")
    assert r.status_code == 200 and r.json()["status"] == "active"


async def test_withdraw_consent_blocks_learner(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id, accessMode="pin_login")
    username = (await put(client, f"/api/v1/profiles/{child['id']}/credential", {"secret": "482915"})).json()[
        "username"
    ]
    await enrol_device(client)
    parent_cookies = dict(client.cookies)

    sign_out_keep_device(client)
    await client.post("/api/v1/auth/learner/login", json={"username": username, "secret": "482915"})
    learner_token = client.cookies.get("__Host-bk_session")

    client.cookies.clear()
    for k, v in parent_cookies.items():
        client.cookies.set(k, v)
    r = await post(client, f"/api/v1/profiles/{child['id']}/consent/withdraw")
    assert r.status_code == 202
    withdrawn = await _scalar(
        client, "SELECT withdrawn_at IS NOT NULL FROM family.consent_records WHERE profile_id = :p", p=child["id"]
    )
    assert withdrawn is True
    r = await post(client, f"/api/v1/profiles/{child['id']}/deletion/cancel")
    assert r.status_code == 409 and r.json()["code"] == "consent_withdrawn"

    client.cookies.clear()
    client.cookies.set("__Host-bk_session", learner_token)
    assert (await client.get("/api/v1/auth/me")).status_code == 401  # learner session revoked
    client.cookies.clear()
    client.cookies.set("__Host-bk_device", parent_cookies["__Host-bk_device"])
    r = await client.post("/api/v1/auth/learner/login", json={"username": username, "secret": "482915"})
    assert r.status_code == 403 and r.json()["code"] == "profile_unavailable"


async def test_account_deletion(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    r = await delete(client, "/api/v1/account")
    assert r.status_code == 409 and r.json()["code"] == "children_exist"
    await delete(client, f"/api/v1/profiles/{child['id']}")
    r = await delete(client, "/api/v1/account")
    assert r.status_code == 202
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_account_pending_deletion_needs_explicit_cancel(client: AsyncClient, sms: CaptureSmsSender) -> None:
    """Review F6: during the grace period the account is suspended, and signing in again
    requires choosing to cancel the deletion."""
    await login(client, sms)
    r = await post(client, "/api/v1/profiles/self", {"displayName": "Deepa", "preferredLanguage": "en"})
    assert r.status_code == 201, r.text
    assert (await delete(client, "/api/v1/account")).status_code == 202
    assert await _scalar(client, "SELECT status FROM identity.accounts") == "pending_deletion"

    client.cookies.clear()
    r = await login(client, sms, signup=None)
    assert r.status_code == 409 and r.json()["code"] == "account_pending_deletion"
    assert r.json()["deletionScheduledFor"]
    assert "__Host-bk_session" not in r.cookies

    phone = "+919876543210"
    assert (await client.post("/api/v1/auth/otp/request", json={"phone": phone})).status_code == 202
    r = await client.post(
        "/api/v1/auth/otp/verify", json={"phone": phone, "code": sms.sent[phone], "cancelDeletion": True}
    )
    assert r.status_code == 200, r.text
    assert await _scalar(client, "SELECT status FROM identity.accounts") == "active"
    assert await _scalar(client, "SELECT status FROM family.learner_profiles WHERE kind = 'self'") == "active"
    assert await _scalar(client, "SELECT status FROM platform.deletion_requests") == "cancelled"
    assert (await client.get("/api/v1/auth/me")).status_code == 200


@pytest.mark.needs_real_postgres
async def test_consent_records_are_append_only(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        with pytest.raises(DBAPIError, match="append-only"):
            await s.execute(
                text("UPDATE family.consent_records SET purposes = ARRAY['learning_service'] WHERE profile_id = :p"),
                {"p": child["id"]},
            )
        await s.rollback()
        with pytest.raises(DBAPIError, match="under retention"):
            await s.execute(text("DELETE FROM family.consent_records WHERE profile_id = :p"), {"p": child["id"]})
        await s.rollback()


async def test_erase_profile_cascades_and_keeps_consent_evidence(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await _parent_with_child(client, sms, notice_id)
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        await s.execute(text("SELECT platform.erase_profile(:p, 'user_request', NULL)"), {"p": child["id"]})
        await s.commit()
        assert (await s.execute(text("SELECT count(*) FROM family.learner_profiles"))).scalar_one() == 0
        assert (await s.execute(text("SELECT count(*) FROM controls.child_controls"))).scalar_one() == 0
        row = (await s.execute(text("SELECT profile_id, subject_ref FROM family.consent_records"))).one()
        assert row.profile_id is None and row.subject_ref is not None


@pytest.mark.needs_real_postgres
async def test_database_trigger_enforces_child_limit(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """Backstop for races: the DB trigger refuses a 7th child even if the API check is bypassed."""
    await login(client, sms)
    for i in range(6):
        await post(client, "/api/v1/profiles/children", child_payload(notice_id, displayName=f"Kid{i}"))
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        with pytest.raises(DBAPIError, match="child profile limit"):
            await s.execute(
                text(
                    "INSERT INTO family.learner_profiles (owner_account_id, kind, display_name, birth_year, birth_month, "
                    "current_band, access_mode) SELECT owner_account_id, 'child', 'Kid7', birth_year, birth_month, "
                    "current_band, access_mode FROM family.learner_profiles LIMIT 1"
                )
            )
        await s.rollback()
