"""Integration tests: a parent corrects a child's birth date (BR-ACC-3)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import ist_today
from tests.integration.helpers import child_payload, login, post, put
from tests.integration.journey_fixtures import sql

pytestmark = pytest.mark.integration


def _year(age: int) -> int:
    return ist_today().year - age


async def _child(client: AsyncClient, sms: CaptureSmsSender, notice_id: str, age: int = 10, **extra: object) -> dict:
    await login(client, sms)
    r = await post(client, "/api/v1/profiles/children", child_payload(notice_id, birthYear=_year(age), **extra))
    assert r.status_code == 201, r.text
    return r.json()


def _url(child: dict) -> str:
    return f"/api/v1/profiles/{child['id']}/birth-date"


async def test_a_correction_inside_the_same_band_is_counted_and_audited(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await _child(client, sms, notice_id, age=10)
    r = await put(client, _url(child), {"birthYear": _year(11), "birthMonth": 2})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["bandChanged"] is False and body["correctionsLeft"] == 1
    assert body["profile"]["band"] == "9-12"
    row = (await sql(client, "SELECT birth_year, birth_month, birth_corrections FROM family.learner_profiles")).one()
    assert (row.birth_year, row.birth_month, row.birth_corrections) == (_year(11), 2, 1)
    audit = (
        await sql(client, "SELECT metadata FROM platform.audit_log WHERE action = 'profile.birth_date_corrected'")
    ).one()
    assert audit.metadata["correction_number"] == 1 and audit.metadata["band_to"] == "9-12"


async def test_only_two_corrections_are_allowed(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id, age=10)
    assert (await put(client, _url(child), {"birthYear": _year(11), "birthMonth": 2})).status_code == 200
    assert (await put(client, _url(child), {"birthYear": _year(10), "birthMonth": 3})).status_code == 200
    r = await put(client, _url(child), {"birthYear": _year(11), "birthMonth": 4})
    assert r.status_code == 409 and r.json()["code"] == "birth_correction_limit"


async def test_moving_down_to_under_13_switches_off_ai_and_teen_login(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await _child(client, sms, notice_id, age=15, accessMode="teen_login")
    r = await put(client, f"/api/v1/profiles/{child['id']}/credential", {"secret": "A-long-teen-pass-1"})
    assert r.status_code == 200, r.text
    r = await put(client, _url(child), {"birthYear": _year(10), "birthMonth": 1})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["bandChanged"] is True and body["profile"]["band"] == "9-12"
    assert body["profile"]["accessMode"] == "child_mode"
    ctl = (
        await sql(
            client,
            "SELECT ai_followups_per_day, generations_enabled, generations_per_day, conversation_review "
            "FROM controls.child_controls",
        )
    ).one()
    assert (ctl.ai_followups_per_day, ctl.generations_enabled, ctl.generations_per_day) == (0, False, 0)
    assert ctl.conversation_review is False
    assert (await sql(client, "SELECT count(*) AS n FROM identity.learner_credentials")).one().n == 0


async def test_moving_up_a_band_applies_that_bands_rules(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await _child(client, sms, notice_id, age=7)
    r = await put(client, _url(child), {"birthYear": _year(14), "birthMonth": 1})
    assert r.status_code == 200, r.text
    assert r.json()["profile"]["band"] == "13-17"
    row = (await sql(client, "SELECT current_band, access_mode FROM family.learner_profiles")).one()
    assert (row.current_band, row.access_mode) == ("13-17", "child_mode")


@pytest.mark.parametrize(
    ("age", "code"),
    [(3, "too_young"), (19, "is_adult")],
)
async def test_birth_dates_outside_the_child_range_are_refused(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, age: int, code: str
) -> None:
    child = await _child(client, sms, notice_id, age=10)
    r = await put(client, _url(child), {"birthYear": _year(age), "birthMonth": 1})
    assert r.status_code == 422 and r.json()["code"] == code
    # A refused correction is not counted.
    assert (await sql(client, "SELECT birth_corrections FROM family.learner_profiles")).one()[0] == 0


async def test_an_unchanged_date_is_refused(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _child(client, sms, notice_id, age=10)
    r = await put(client, _url(child), {"birthYear": _year(10), "birthMonth": 1})
    assert r.status_code == 422 and r.json()["code"] == "birth_date_unchanged"


async def test_another_parent_gets_404_and_child_mode_is_blocked(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await _child(client, sms, notice_id, age=10)
    await put(client, "/api/v1/account/pin", {"pin": "4829"})
    await post(client, "/api/v1/session/active-profile", {"profileId": child["id"], "childMode": True})
    r = await put(client, _url(child), {"birthYear": _year(11), "birthMonth": 2})
    assert r.status_code == 403  # parent actions are blocked inside child mode
    client.cookies.clear()
    await login(client, sms, phone="+919812345678")
    r = await put(client, _url(child), {"birthYear": _year(11), "birthMonth": 2})
    assert r.status_code == 404
