"""Frequent dispatch job: sends queued parent alerts between the nightly runs.

A safety alert must not wait until 02:30. In production this runs as a Cloud Run Job started by
Cloud Scheduler every few minutes:

    python -m balkadu.modules.notifications.dispatch_job      # uses BALKADU_DATABASE_URL

It only sends what is queued (`dispatch_pending`); queuing and the weekly report stay in the
nightly job. Two runs overlapping is safe: each message is claimed with `FOR UPDATE SKIP LOCKED`.

Exit codes: 0 = done (a send that failed will be retried on the next run, so it is not an error
yet); 1 = at least one message used its last attempt and will never be sent, a human must look;
2 = the job crashed (including an unreachable database, 10 s connect timeout). Each run logs
`notification_dispatch`."""

from __future__ import annotations

import asyncio
import sys
from dataclasses import asdict

import structlog
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from balkadu.modules.notifications.email import EmailSender, build_email_sender
from balkadu.modules.notifications.service import DispatchResult, dispatch_pending

log = structlog.get_logger(__name__)


async def run_dispatch(
    engine: AsyncEngine, sender: EmailSender, *, batches: int = 10, batch_size: int = 100
) -> DispatchResult:
    """Send queued messages, up to `batches` batches. Stops early when a batch finds nothing to
    do, or when every message in it failed (the provider is probably down; the next run retries)."""
    total = DispatchResult()
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    for _ in range(batches):
        got = await dispatch_pending(sessionmaker, sender, limit=batch_size)
        total.sent += got.sent
        total.failed += got.failed
        total.gave_up += got.gave_up
        total.suppressed += got.suppressed
        handled = got.sent + got.failed + got.suppressed
        if handled < batch_size or got.sent + got.suppressed == 0:
            break
    level = log.error if total.gave_up else log.info
    level("notification_dispatch", **asdict(total))
    return total


async def _main() -> int:
    from balkadu.platform.config import get_settings
    from balkadu.platform.logging import configure_logging

    settings = get_settings()
    configure_logging(json=settings.env != "development")
    engine = create_async_engine(
        settings.database_url, pool_size=1, max_overflow=0, connect_args={"connect_timeout": 10}
    )
    try:
        result = await run_dispatch(engine, build_email_sender(settings.email_provider))
    except Exception:
        log.exception("notification_dispatch_crashed")
        return 2
    finally:
        await engine.dispose()
    return 1 if result.gave_up else 0


def main() -> int:
    if sys.platform == "win32":
        # psycopg's async driver cannot use the Proactor loop.
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # type: ignore[attr-defined]
    return asyncio.run(_main())


if __name__ == "__main__":
    sys.exit(main())
