"""Integration tests: parent controls API (FR-M7-01, FR-M7-02, US-M7-01; caps from review F11)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from balkadu.modules.family.policy import BLOCKABLE_CATEGORIES
from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import ist_today
from tests.integration.helpers import child_payload, delete, login, patch, post, put

pytestmark = pytest.mark.integration

TEEN = {"birthYear": ist_today().year - 15, "accessMode": "teen_login", "displayName": "Isha"}


async def _audit_count(client: AsyncClient, action: str) -> int:
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        return (
            await s.execute(text("SELECT count(*) FROM platform.audit_log WHERE action = :a"), {"a": action})
        ).scalar_one()


async def _child(client: AsyncClient, sms: CaptureSmsSender, notice_id: str, **overrides: object) -> dict:
    await login(client, sms)
    r = await post(client, "/api/v1/profiles/children", child_payload(notice_id, **overrides))
    assert r.status_code == 201, r.text
    return r.json()


def _url(child: dict) -> str:
    return f"/api/v1/profiles/{child['id']}/controls"


async def test_read_defaults_and_caps(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id)  # 9-12
    r = await client.get(_url(child))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["controls"] == {
        "dailyTimeLimitMin": 60,
        "aiFollowupsPerDay": 0,
        "generationsEnabled": False,
        "generationsPerDay": 0,
        "blockedCategories": [],
        "conversationReview": False,
        "weeklyEmail": True,
    }
    assert body["caps"]["band"] == "9-12"
    assert body["caps"]["timeLimit"] == {"min": 15, "max": 180, "required": True}
    assert body["caps"]["maxFollowupsPerDay"] == 0 and body["caps"]["generationsAllowed"] is False
    assert body["caps"]["conversationReviewAvailable"] is False
    assert body["caps"]["blockableCategories"] == list(BLOCKABLE_CATEGORIES)
    assert body["updatedAt"]


async def test_parent_sets_limits_and_child_profile_reflects_them(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """US-M7-01 AC1 (45 minutes for a 10-year-old) and FR-M7-02: the next read sees the change."""
    child = await _child(client, sms, notice_id)
    r = await patch(
        client,
        _url(child),
        {"dailyTimeLimitMin": 45, "blockedCategories": ["war_and_conflict", "war_and_conflict"], "weeklyEmail": False},
    )
    assert r.status_code == 200, r.text
    c = r.json()["controls"]
    assert c["dailyTimeLimitMin"] == 45 and c["blockedCategories"] == ["war_and_conflict"] and not c["weeklyEmail"]
    profile = (await client.get(f"/api/v1/profiles/{child['id']}")).json()
    assert profile["controls"]["dailyTimeLimitMin"] == 45
    assert await _audit_count(client, "controls.updated") == 1


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"aiFollowupsPerDay": 1}, "followups_over_cap"),
        ({"generationsEnabled": True}, "generations_not_allowed"),
        ({"generationsPerDay": 1}, "generations_over_cap"),
        ({"dailyTimeLimitMin": None}, "time_limit_required"),
        ({"dailyTimeLimitMin": 200}, "time_limit_out_of_range"),
        ({"conversationReview": True}, "conversation_review_not_available"),
        ({"blockedCategories": ["dragons"]}, "category_unknown"),
    ],
)
async def test_under_13_caps_enforced(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, body: dict, code: str
) -> None:
    """Under-13s get no AI free text (D-012) and a required time limit within the band range."""
    child = await _child(client, sms, notice_id)
    r = await patch(client, _url(child), body)
    assert r.status_code == 422, r.text
    assert r.json()["code"] == code
    assert r.json()["caps"]["band"] == "9-12"
    assert (await client.get(_url(child))).json()["controls"]["aiFollowupsPerDay"] == 0
    assert await _audit_count(client, "controls.updated") == 0


async def test_little_learner_time_range(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id, birthYear=ist_today().year - 7)
    assert child["band"] == "5-8"
    assert (await patch(client, _url(child), {"dailyTimeLimitMin": 90})).status_code == 200
    r = await patch(client, _url(child), {"dailyTimeLimitMin": 120})
    assert r.status_code == 422 and r.json()["code"] == "time_limit_out_of_range"


async def test_teen_controls_within_caps(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id, **TEEN)
    assert child["band"] == "13-17"
    r = await patch(client, _url(child), {"aiFollowupsPerDay": 15, "generationsPerDay": 5, "dailyTimeLimitMin": None})
    assert r.status_code == 200, r.text
    assert r.json()["controls"]["dailyTimeLimitMin"] is None  # "no daily limit" allowed for teens
    assert r.json()["caps"]["maxFollowupsPerDay"] == 15
    r = await patch(client, _url(child), {"aiFollowupsPerDay": 16})
    assert r.status_code == 422 and r.json()["code"] == "followups_over_cap"
    # US-M7-01 AC2: an allowance of 0 is a valid choice.
    r = await patch(client, _url(child), {"aiFollowupsPerDay": 0, "generationsEnabled": False})
    assert r.status_code == 200 and r.json()["controls"]["aiFollowupsPerDay"] == 0


async def test_conversation_review_is_recorded_for_the_teen_notice(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """FR-M6-03: the teen is told when review is switched on; the audit row is the notification source."""
    child = await _child(client, sms, notice_id, **TEEN)
    assert (await patch(client, _url(child), {"conversationReview": True})).status_code == 200
    assert await _audit_count(client, "controls.conversation_review_on") == 1
    assert (await patch(client, _url(child), {"conversationReview": False})).status_code == 200
    assert await _audit_count(client, "controls.conversation_review_off") == 1


async def test_unchanged_values_write_no_audit(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id)
    r = await patch(client, _url(child), {"dailyTimeLimitMin": 60, "weeklyEmail": True})
    assert r.status_code == 200
    assert await _audit_count(client, "controls.updated") == 0


async def test_required_fields_cannot_be_null(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id)
    r = await patch(client, _url(child), {"weeklyEmail": None})
    assert r.status_code == 422 and r.json()["code"] == "field_required"


async def test_unknown_fields_rejected(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id)
    r = await patch(client, _url(child), {"streaksEnabled": True})
    assert r.status_code == 422


async def test_other_parents_get_404(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id)
    client.cookies.clear()
    await login(client, sms, phone="+919811111111")
    assert (await client.get(_url(child))).status_code == 404
    assert (await patch(client, _url(child), {"dailyTimeLimitMin": 30})).status_code == 404


async def test_not_in_child_mode(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id)
    assert (await put(client, "/api/v1/account/pin", {"pin": "4829"})).status_code == 204
    r = await post(client, "/api/v1/session/active-profile", {"profileId": child["id"], "childMode": True})
    assert r.status_code == 204
    r = await patch(client, _url(child), {"dailyTimeLimitMin": 180})
    assert r.status_code == 403 and r.json()["code"] == "child_mode_active"
    assert (await client.get(_url(child))).status_code == 403


async def test_self_profiles_have_no_controls(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await login(client, sms)
    me = (await post(client, "/api/v1/profiles/self", {"displayName": "Deepa"})).json()
    r = await client.get(f"/api/v1/profiles/{me['id']}/controls")
    assert r.status_code == 409 and r.json()["code"] == "not_child_profile"


async def test_pending_deletion_is_read_only(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id)
    assert (await delete(client, f"/api/v1/profiles/{child['id']}")).status_code == 202
    assert (await client.get(_url(child))).status_code == 200
    r = await patch(client, _url(child), {"dailyTimeLimitMin": 30})
    assert r.status_code == 409 and r.json()["code"] == "profile_pending_deletion"
