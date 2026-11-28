"""Shared setup for journey library and Studio tests: staff, topic nodes, journey content per
band, and learners of each band."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from httpx import AsyncClient
from sqlalchemy import text

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import ist_today
from tests.integration.helpers import child_payload, login, post, put

STAFF_PHONE = "+919800000001"
PARENT_PHONE = "+919876543210"


async def make_staff(client: AsyncClient, sms: CaptureSmsSender) -> None:
    client.cookies.clear()
    await login(client, sms, phone=STAFF_PHONE)
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        await s.execute(text("UPDATE identity.accounts SET is_staff = true WHERE phone_e164 = :p"), {"p": STAFF_PHONE})
        await s.execute(
            text(
                "INSERT INTO identity.staff_roles (account_id, role) "
                "SELECT id, 'reviewer' FROM identity.accounts WHERE phone_e164 = :p ON CONFLICT DO NOTHING"
            ),
            {"p": STAFF_PHONE},
        )
        await s.commit()


async def skill_node(client: AsyncClient, code: str = "MATH.FRAC.UNIT", title: str = "Unit fractions") -> dict:
    """As staff: a maths chapter and a skill under it (search finds chapters and skills)."""
    maths = (await client.get("/api/v1/content/nodes", params={"kind": "subject", "subject": "maths"})).json()[0]
    chapter_code = code.rsplit(".", 1)[0]
    existing = (await client.get("/api/v1/content/nodes", params={"kind": "chapter", "subject": "maths"})).json()
    chapter = next((c for c in existing if c["code"] == chapter_code), None)
    if chapter is None:
        r = await post(
            client,
            "/api/v1/admin/content/nodes",
            {
                "kind": "chapter",
                "code": chapter_code,
                "subjectCode": "maths",
                "title": {"en": "Fractions"},
                "parentId": maths["id"],
            },
        )
        assert r.status_code == 201, r.text
        chapter = r.json()
    r = await post(
        client,
        "/api/v1/admin/content/nodes",
        {"kind": "skill", "code": code, "subjectCode": "maths", "title": {"en": title}, "parentId": chapter["id"]},
    )
    assert r.status_code == 201, r.text
    return r.json()


_MCQ = {
    "type": "mcq",
    "stem": "Which fraction is bigger?",
    "options": ["1/3", "1/4", "1/5"],
    "correctIndex": 0,
    "distractorRationales": ["bigger denominator means bigger", "same"],
    "hints": ["Think of sharing a roti."],
    "explanation": "Sharing among fewer people gives bigger pieces.",
    "difficulty": 2,
}
_FILL = {
    "type": "fill_blank",
    "sentence": "Half of 8 is ___.",
    "answerKind": "integer",
    "accepted": ["4"],
    "hints": [],
    "explanation": "8 shared in 2 equal parts is 4 each.",
    "difficulty": 2,
}
_MATCH = {
    "type": "matching",
    "instruction": "Match each fraction to its name.",
    "pairs": [{"left": "1/2", "right": "half"}, {"left": "1/4", "right": "quarter"}],
    "hints": [],
    "explanation": "Halves and quarters are common unit fractions.",
    "difficulty": 1,
}
_CREATE = {
    "type": "explain_back",
    "question": "Explain why 1/3 is bigger than 1/4.",
    "rubricKeyIdeas": ["same whole", "fewer equal parts are bigger"],
    "exemplarAnswer": "Split into 3 parts, each part is bigger than when split into 4.",
    "difficulty": 3,
}


def content(band: str = "9-12", **overrides: Any) -> dict[str, Any]:
    items: list[dict] = [deepcopy(_MCQ), deepcopy(_MCQ) | {"stem": "Which is smaller?", "correctIndex": 2}]
    if band == "5-8":
        items += [deepcopy(_MATCH), deepcopy(_MCQ) | {"stem": "Pick the biggest piece."}]
    else:
        items += [deepcopy(_FILL), deepcopy(_MATCH)]
    body: dict[str, Any] = {
        "title": "Comparing unit fractions",
        "learningObjective": "Compare unit fractions",
        "hook": "You and your friends share a roti.",
        "cards": [
            {
                "heading": "Equal parts",
                "body": "A fraction is a part of a whole. The parts are equal.",
                "example": "A roti cut into 4 equal pieces.",
                "keyTerms": [{"term": "fraction", "definition": "a part"}],
            },
            {"heading": "Fewer parts", "body": "Fewer parts make bigger pieces. So 1/3 is bigger than 1/4."},
        ],
        "visuals": [
            {
                "spec": {
                    "template": "bar_model",
                    "bars": [{"label": "1/3", "parts": 3, "filled": 1}, {"label": "1/4", "parts": 4, "filled": 1}],
                    "caption": "Same whole, different parts",
                },
                "notice": ["The 1/3 piece is longer."],
            }
        ],
        "items": items,
        "recap": "Fewer equal parts means bigger pieces.",
        "estimatedMinutes": 8,
    }
    if band in ("13-17", "18+"):
        body["createPrompt"] = deepcopy(_CREATE)
    return body | overrides


async def authored_journey(
    client: AsyncClient, node: dict, band: str = "9-12", language: str = "en", publish: bool = True, **content_kw: Any
) -> dict:
    """As staff: create (and by default publish) a journey."""
    r = await post(
        client,
        "/api/v1/admin/content/journeys",
        {
            "nodeId": node["id"],
            "language": language,
            "ageBand": band,
            "difficulty": 2,
            "content": content(band, **content_kw),
        },
    )
    assert r.status_code == 201, r.text
    journey = r.json()
    if publish:
        r = await post(client, f"/api/v1/admin/content/journeys/{journey['id']}/publish", {"version": 1})
        assert r.status_code == 200, r.text
        journey = r.json()
    return journey


BIRTH_YEAR = {"5-8": 7, "9-12": 10, "13-17": 15}


async def learner(
    client: AsyncClient,
    sms: CaptureSmsSender,
    notice_id: str,
    band: str = "9-12",
    language: str = "en",
    phone: str = PARENT_PHONE,
) -> dict:
    """Sign in as a parent and enter child mode for a child of `band`; or, for 18+, use the
    adult's own profile. Returns the profile."""
    client.cookies.clear()
    await login(client, sms, phone=phone)
    if band == "18+":
        r = await post(client, "/api/v1/profiles/self", {"displayName": "Deepa", "preferredLanguage": language})
        assert r.status_code == 201, r.text
        profile = r.json()
        r = await post(client, "/api/v1/session/active-profile", {"profileId": profile["id"], "childMode": False})
        assert r.status_code == 204, r.text
        return profile
    r = await post(
        client,
        "/api/v1/profiles/children",
        child_payload(notice_id, birthYear=ist_today().year - BIRTH_YEAR[band], preferredLanguage=language),
    )
    assert r.status_code == 201, r.text
    profile = r.json()
    assert profile["band"] == band
    await put(client, "/api/v1/account/pin", {"pin": "4829"})
    r = await post(client, "/api/v1/session/active-profile", {"profileId": profile["id"], "childMode": True})
    assert r.status_code == 204, r.text
    return profile


async def sql(client: AsyncClient, statement: str, **params: object) -> Any:
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        result = await s.execute(text(statement), params)
        await s.commit()
        return result
