"""Notification outbox and dispatcher (P9).

`enqueue_for_guardians` writes outbox rows in the caller's transaction (or inside a
`write_after_request` write, for events that come with an error response). `dispatch_pending`
sends queued rows, each in its own transaction, so one bad address never blocks the rest.
Delivery is at-least-once per message; a failure is retried up to `MAX_ATTEMPTS` runs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from balkadu.modules.notifications import templates
from balkadu.modules.notifications.email import Email, EmailSender
from balkadu.platform.config import get_settings

log = structlog.get_logger(__name__)

MAX_ATTEMPTS = 5


async def enqueue_for_guardians(
    session: AsyncSession, profile_id: UUID, template: str, *, dedupe_key: str | None = None
) -> int:
    """Queue `template` for the child's owner and guardians. Returns how many rows were added."""
    assert template in templates.TEMPLATES
    rows = (
        await session.execute(
            text(
                "INSERT INTO notifications.messages (account_id, channel, template, locale, params, dedupe_key) "
                "SELECT a.id, 'email', :t, COALESCE(a.locale, 'en'), "
                "jsonb_build_object('profileId', CAST(:p AS text)), :k "
                "FROM identity.accounts a WHERE a.id IN ("
                "  SELECT owner_account_id FROM family.learner_profiles WHERE id = :p "
                "  UNION SELECT guardian_account_id FROM family.guardianships WHERE profile_id = :p) "
                "ON CONFLICT (account_id, template, dedupe_key) WHERE dedupe_key IS NOT NULL DO NOTHING "
                "RETURNING id"
            ),
            {"t": template, "p": profile_id, "k": dedupe_key},
        )
    ).all()
    return len(rows)


@dataclass
class DispatchResult:
    sent: int = 0
    failed: int = 0  # send errors, including the ones that will be retried
    gave_up: int = 0  # messages that just used their last attempt and will not be tried again
    suppressed: int = 0


async def dispatch_pending(
    sessionmaker: async_sessionmaker[AsyncSession], sender: EmailSender, *, limit: int = 100
) -> DispatchResult:
    result = DispatchResult()
    async with sessionmaker() as s:
        ids = list(
            (
                await s.execute(
                    text(
                        "SELECT id FROM notifications.messages WHERE status = 'queued' AND channel = 'email' "
                        "ORDER BY created_at LIMIT :n"
                    ),
                    {"n": limit},
                )
            ).scalars()
        )
    for message_id in ids:
        async with sessionmaker() as s, s.begin():
            outcome = await _send_one(s, sender, message_id)
        if outcome == "gave_up":
            result.gave_up += 1
            outcome = "failed"
        setattr(result, outcome, getattr(result, outcome) + 1)
    return result


async def _send_one(session: AsyncSession, sender: EmailSender, message_id: UUID) -> str:
    row = (
        await session.execute(
            text(
                "SELECT m.template, m.locale, m.params, m.attempts, m.account_id, a.email, "
                "(SELECT display_name FROM family.learner_profiles "
                "WHERE id = CAST(m.params ->> 'profileId' AS uuid)) AS child "
                "FROM notifications.messages m LEFT JOIN identity.accounts a ON a.id = m.account_id "
                "WHERE m.id = :i AND m.status = 'queued' FOR UPDATE OF m SKIP LOCKED"
            ),
            {"i": message_id},
        )
    ).first()
    if row is None:
        return "suppressed"
    if row.template == "weekly_report.v1" and row.email:
        rendered = await _weekly(session, row)
        if rendered is None:  # no children left to report on
            await _mark(session, message_id, "suppressed", error="no_children")
            return "suppressed"
    elif not row.email or row.child is None:
        # Phone-only accounts have nowhere to send to; a deleted profile has nothing to talk about.
        await _mark(session, message_id, "suppressed", error="no_email" if not row.email else "no_profile")
        return "suppressed"
    else:
        rendered = templates.render(row.template, row.child)
    try:
        provider_id = await sender.send(Email(row.email, rendered.subject, rendered.body, row.template, row.locale))
    except Exception as exc:  # a provider failure must not stop the batch
        attempts = row.attempts + 1
        log.warning("notification_send_failed", template=row.template, attempt=attempts, error=type(exc).__name__)
        final = attempts >= MAX_ATTEMPTS
        await session.execute(
            text("UPDATE notifications.messages SET attempts = :a, status = :s, error_code = :e WHERE id = :i"),
            {"a": attempts, "s": "failed" if final else "queued", "e": type(exc).__name__, "i": message_id},
        )
        return "gave_up" if final else "failed"
    await session.execute(
        text(
            "UPDATE notifications.messages SET status = 'sent', sent_at = now(), provider = 'email', "
            "provider_message_id = :pid, attempts = attempts + 1 WHERE id = :i"
        ),
        {"pid": provider_id, "i": message_id},
    )
    return "sent"


async def _mark(session: AsyncSession, message_id: UUID, status: str, *, error: str) -> None:
    await session.execute(
        text("UPDATE notifications.messages SET status = :s, error_code = :e WHERE id = :i"),
        {"s": status, "e": error, "i": message_id},
    )


async def _weekly(session: AsyncSession, row) -> templates.Rendered | None:  # type: ignore[no-untyped-def]
    """The weekly report is built at send time from the week in `params`; the outbox row holds no text."""
    from balkadu.modules.intelligence import service as intelligence
    from balkadu.modules.reports import service as reports

    end = date.fromisoformat(row.params["weekEnd"])
    children = await reports.children_for_account(session, row.account_id)
    if not children:
        return None
    out: list[templates.WeeklyChild] = []
    for child in children:
        s = await reports.child_summary(session, child, end)
        active = s.journeys_completed_period > 0 or bool(s.mastered_this_period)
        starter = None
        if not active:
            recs = await intelligence.recommend(session, child)
            first = next((r for r in recs if r.type in ("next", "continue", "practise")), None)
            if first is not None:
                starter = str(first.params.get("skill") or first.params.get("title") or "") or None
        out.append(
            templates.WeeklyChild(
                name=s.display_name,
                mastered=[x.title.get("en", "") for x in s.mastered_this_period],
                journeys=s.journeys_completed_period,
                minutes=sum(d.minutes for d in s.daily_minutes),
                topics=s.topics_explored,
                needs_help=[x.title.get("en", "") for x in s.needs_help],
                flags=s.safety_flags_period,
                starter=starter,
            )
        )
    return templates.weekly_report(out, get_settings().public_app_url)
