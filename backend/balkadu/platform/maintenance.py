"""Nightly maintenance job: executes due deletions, applies retention (review F4) and
queues the human-review sample of auto-validated journeys (review F5, D-012).

The SQL functions `platform.process_due_deletions()` and `platform.run_retention()` do the
work; this module is the scheduler-facing entry point. In production it runs as a Cloud Run
Job triggered by Cloud Scheduler once a night (no Celery needed):

    python -m balkadu.platform.maintenance            # uses BALKADU_DATABASE_URL

Exit codes: 0 = done and nothing failed; 1 = some deletion requests are in `failed` state
(they need a human); 2 = the job itself crashed. Each run logs `nightly_maintenance` and writes
a `maintenance.nightly_run` audit row, so an alert can fire when either is missing for more
than 26 hours or when the exit code is non-zero.

The key-value store needs no erasure step: it holds only HMAC-keyed OTP and rate-limit
counters that expire within an hour, never names or contact details."""

from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import asdict, dataclass, field
from typing import Any

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from balkadu.modules.family.bands import refresh_bands
from balkadu.modules.intelligence.service import refresh_fading
from balkadu.modules.notifications.email import EmailSender, build_email_sender
from balkadu.modules.notifications.service import dispatch_pending
from balkadu.modules.reports.service import enqueue_weekly_reports
from balkadu.platform.audit import audit
from balkadu.platform.timeutil import utcnow

log = structlog.get_logger(__name__)

_DUE = text("SELECT count(*) FROM platform.deletion_requests WHERE status = 'scheduled' AND grace_until <= now()")
_FAILED = text("SELECT count(*) FROM platform.deletion_requests WHERE status = 'failed'")


@dataclass
class MaintenanceResult:
    deletions_completed: int = 0
    deletions_still_due: int = 0
    deletions_failed_total: int = 0
    retention: dict[str, Any] = field(default_factory=dict)
    review_samples_queued: int = 0
    skills_faded: int = 0
    notifications_sent: int = 0
    notifications_failed: int = 0
    bands_moved: int = 0
    children_turned_18: int = 0
    weekly_reports_queued: int = 0

    @property
    def ok(self) -> bool:
        return self.deletions_failed_total == 0


async def run_nightly(
    engine: AsyncEngine,
    *,
    batch_size: int = 100,
    max_batches: int = 50,
    email_sender: EmailSender | None = None,
) -> MaintenanceResult:
    """Run one maintenance pass. Each deletion batch commits on its own, so a crash part-way
    keeps the work already done and the next run continues from there."""
    result = MaintenanceResult()

    for _ in range(max_batches):
        async with engine.begin() as conn:
            done = (
                await conn.execute(text("SELECT platform.process_due_deletions(:n)"), {"n": batch_size})
            ).scalar_one()
            result.deletions_completed += done
            remaining = (await conn.execute(_DUE)).scalar_one()
        if remaining == 0:
            break
    result.deletions_still_due = remaining

    async with engine.begin() as conn:
        summary = (await conn.execute(text("SELECT platform.run_retention()"))).scalar_one()
        result.retention = summary if isinstance(summary, dict) else json.loads(summary)
        # Idempotency records for synced attempts (FR-M3-07): a retry after 30 days is not expected.
        purged = await conn.execute(
            text("DELETE FROM activities.attempt_requests WHERE created_at < now() - interval '30 days'")
        )
        result.retention["attempt_requests"] = purged.rowcount
        result.deletions_failed_total = (await conn.execute(_FAILED)).scalar_one()
        # Human-review sampling of auto-validated journeys, rate from platform.config (D-012).
        result.review_samples_queued = (await conn.execute(text("SELECT content.queue_review_samples()"))).scalar_one()

    # Children who crossed an age-band boundary (BR-ACC-4).
    async with AsyncSession(engine) as session, session.begin():
        moved = await refresh_bands(session)
        result.bands_moved, result.children_turned_18 = moved.moved, moved.needs_adult_conversion

    # Mastered skills whose recall has lapsed become `fading` (LEARNING_INTELLIGENCE §8.2).
    async with AsyncSession(engine) as session, session.begin():
        result.skills_faded = await refresh_fading(session)

    # The weekly parent report: queued once per week after Sunday 6 pm IST (idempotent), sent below.
    async with AsyncSession(engine) as session, session.begin():
        result.weekly_reports_queued = await enqueue_weekly_reports(session, utcnow())

    # Queued parent alerts (a frequent scheduler can also run `dispatch_pending` on its own).
    if email_sender is not None:
        sent = await dispatch_pending(async_sessionmaker(engine, expire_on_commit=False), email_sender)
        result.notifications_sent, result.notifications_failed = sent.sent, sent.failed

    # Heartbeat in its own transaction, after the work, so it only exists for a finished run.
    async with AsyncSession(engine) as session, session.begin():
        await audit(
            session,
            actor_type="job",
            actor_ref=None,
            action="maintenance.nightly_run",
            resource_type="platform",
            resource_ref=None,
            metadata=asdict(result),
        )

    level = log.info if result.ok and result.deletions_still_due == 0 else log.error
    level("nightly_maintenance", **asdict(result))
    return result


async def _main() -> int:
    from balkadu.platform.config import get_settings
    from balkadu.platform.logging import configure_logging

    settings = get_settings()
    configure_logging(json=settings.env != "development")
    # A bounded connect timeout so an unreachable database fails the job (exit 2) instead of hanging.
    engine = create_async_engine(
        settings.database_url, pool_size=1, max_overflow=0, connect_args={"connect_timeout": 10}
    )
    try:
        result = await run_nightly(engine, email_sender=build_email_sender(settings.email_provider))
    except Exception:
        log.exception("nightly_maintenance_crashed")
        return 2
    finally:
        await engine.dispose()
    return 0 if result.ok else 1


def main() -> int:
    if sys.platform == "win32":
        # psycopg's async driver cannot use the Proactor loop.
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # type: ignore[attr-defined]
    return asyncio.run(_main())


if __name__ == "__main__":
    sys.exit(main())
