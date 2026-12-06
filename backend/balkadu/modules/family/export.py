"""Data export: everything BALKADU holds about one learner profile, as one JSON document (DPDP
right of access; the Settings "Download my data" button).

Completeness is enforced by a test: every table that has a profile column must appear in
`SECTIONS` or in `EXCLUDED` with a reason, so a new table cannot be forgotten.

What is left out, and why: secrets and hashes (credential, PIN, session and device tokens), keys
that identify a person only through our own pseudonymous references, staff-only notes, and
technical bookkeeping with no personal content. Nothing is rewritten: values are the stored ones."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.family.models import LearnerProfile
from balkadu.platform.timeutil import utcnow

EXPORT_VERSION = "balkadu.export.v1"


@dataclass(frozen=True)
class Section:
    key: str
    table: str
    where: str  # uses :p for the profile id; may use alias t
    order: str
    drop: tuple[str, ...] = ()


_P = "t.profile_id = :p"

SECTIONS: tuple[Section, ...] = (
    Section("profile", "family.learner_profiles", "t.id = :p", "t.created_at", ("owner_account_id",)),
    Section("controls", "controls.child_controls", _P, "t.profile_id", ("updated_by",)),
    Section(
        "consent",
        "family.consent_records",
        _P,
        "t.granted_at",
        ("subject_ref", "parent_ref", "parent_account_id", "ref_key_version", "ip_hash", "device_hash", "scope_ref"),
    ),
    Section("lessonSessions", "studio.journey_sessions", _P, "t.started_at"),
    Section("journeyRequests", "studio.generation_jobs", _P, "t.created_at", ("cost_inr",)),
    Section("followUps", "studio.followups", _P, "t.created_at", ("ai_call_id",)),
    Section("answers", "activities.attempts", _P, "t.created_at", ("ai_call_id",)),
    Section(
        "explainBackGradings",
        "activities.gradings",
        "t.attempt_id IN (SELECT id FROM activities.attempts WHERE profile_id = :p)",
        "t.created_at",
        ("ai_call_id",),
    ),
    Section("evidence", "intelligence.evidence", _P, "t.occurred_at"),
    Section("skillMastery", "intelligence.mastery", _P, "t.skill_id"),
    Section("skillMasteryChanges", "intelligence.mastery_transitions", _P, "t.profile_id"),
    Section("topicsExplored", "intelligence.explored_topics", _P, "t.first_explored_at"),
    Section("checks", "intelligence.diagnostics", _P, "t.taken_at"),
    Section("rewards", "rewards.profile_rewards", _P, "t.profile_id"),
    Section("xp", "rewards.xp_ledger", _P, "t.occurred_at"),
    Section("badges", "rewards.profile_badges", _P, "t.awarded_at"),
    Section("weeklyGoals", "rewards.weekly_goals", _P, "t.week_start"),
    Section("streak", "rewards.streaks", _P, "t.profile_id"),
    Section("classMemberships", "schools.class_memberships", _P, "t.profile_id"),
    Section("timeAndUsage", "metering.daily_usage", _P, "t.usage_date", ("ai_cost_inr",)),
    Section(
        "reportsAndSafety",
        "safety.cases",
        _P,
        "t.opened_at",
        ("subject_ref", "reporter_account_id", "assigned_to", "resolution", "legal_hold", "retain_until"),
    ),
    Section("activityEvents", "analytics.events", _P, "t.profile_id"),
    Section(
        "aiRequests",
        "ai.calls",
        _P,
        "t.created_at",
        ("request_id", "cost_usd", "fx_usd_inr", "cost_inr", "job_id", "provider"),
    ),
)

# table -> why it is not exported (the sign-in username is added to `profile` by hand)
EXCLUDED: dict[str, str] = {
    "identity.learner_credentials": "secret hash; the username is included in the profile section",
    "identity.sessions": "session token hashes",
    "family.guardianships": "describes the parent's account, not the learner (the parent's own export covers it)",
    "safety.moderation_events": "internal moderation records, may name other people's cases",
    "activities.attempt_requests": "technical idempotency records; the answers themselves are exported",
}


async def _rows(session: AsyncSession, s: Section, profile_id: UUID) -> list[dict[str, Any]]:
    drop = ", ".join(f"'{c}'" for c in s.drop)
    expr = f"to_jsonb(t) - ARRAY[{drop}]::text[]" if s.drop else "to_jsonb(t)"
    stmt = text(f"SELECT {expr} AS r FROM {s.table} t WHERE {s.where} ORDER BY {s.order}")  # noqa: S608 (static)
    return [row.r for row in (await session.execute(stmt, {"p": profile_id})).all()]


async def build_export(session: AsyncSession, profile: LearnerProfile) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for section in SECTIONS:
        data[section.key] = await _rows(session, section, profile.id)
    # one-row sections read better as an object
    for single in ("profile", "controls", "rewards", "streak"):
        rows = data[single]
        data[single] = rows[0] if rows else None
    username = (
        await session.execute(
            text("SELECT username::text AS u FROM identity.learner_credentials WHERE profile_id = :p"),
            {"p": profile.id},
        )
    ).first()
    if data["profile"] is not None:
        data["profile"]["username"] = username.u if username else None
    if profile.kind == "self":
        row = (
            await session.execute(
                text(
                    "SELECT to_jsonb(a) - ARRAY['id','status','is_staff']::text[] AS r "
                    "FROM identity.accounts a WHERE id = :a"
                ),
                {"a": profile.owner_account_id},
            )
        ).first()
        data["account"] = row.r if row else None
        prefs = (
            await session.execute(
                text("SELECT to_jsonb(n) - 'account_id' AS r FROM notifications.preferences n WHERE account_id = :a"),
                {"a": profile.owner_account_id},
            )
        ).first()
        data["notificationPreferences"] = prefs.r if prefs else None
    meta: dict[str, Any] = {
        "format": EXPORT_VERSION,
        "generatedAt": utcnow().isoformat(),
        "profileId": str(profile.id),
        "note": (
            "Everything BALKADU stores about this profile. Secrets, internal staff notes and internal "
            "technical references are not included. Times are UTC."
        ),
    }
    return {"export": meta, **data}


def filename(profile_id: UUID, now: datetime | None = None) -> str:
    day = (now or utcnow()).date().isoformat()
    return f"balkadu-data-{str(profile_id)[:8]}-{day}.json"
