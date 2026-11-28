"""Integration tests: under-13s get human-reviewed content only (review F5, D-012).

The Studio isn't built yet, so these test the database rules it will run into."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.maintenance import run_nightly
from tests.integration.helpers import child_payload, login, post

pytestmark = pytest.mark.integration

_JOURNEY = """
WITH j AS (
  INSERT INTO content.journeys (node_id, title, language, age_band, difficulty, source, status,
                                current_version, published_at)
  SELECT id, 'Fractions', 'en', :band, 2, :source, :status,
         CASE WHEN :status = 'published' THEN 1 END,
         CASE WHEN :status = 'published' THEN now() END
  FROM content.nodes WHERE code = 'MATH'
  RETURNING id
)
INSERT INTO content.journey_versions (journey_id, version, schema_version, content)
SELECT id, 1, 1, '{"steps":[{},{},{}]}'::jsonb FROM j
RETURNING journey_id
"""


async def _journey(engine: AsyncEngine, band: str, source: str, status: str = "published") -> str:
    async with engine.begin() as conn:
        return str(
            (await conn.execute(text(_JOURNEY), {"band": band, "source": source, "status": status})).scalar_one()
        )


async def _scalar(engine: AsyncEngine, sql: str, **params: object) -> object:
    async with engine.connect() as conn:
        return (await conn.execute(text(sql), params)).scalar_one()


@pytest.fixture
async def clean_content(engine: AsyncEngine, clean_db: dict[str, str]) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE content.journeys, content.review_tasks, studio.generation_jobs CASCADE"))


@pytest.mark.parametrize("band", ["5-8", "9-12"])
async def test_under_13_journeys_cannot_be_published_unreviewed(
    engine: AsyncEngine, clean_content: None, band: str
) -> None:
    with pytest.raises(IntegrityError, match=r"journeys_under13_reviewed_only|journeys_check"):
        await _journey(engine, band, "library_auto")
    await _journey(engine, band, "library_reviewed")  # reviewed is fine
    await _journey(engine, band, "library_auto", status="draft")  # drafts can wait for review


@pytest.mark.parametrize("band", ["13-17", "18+"])
async def test_teen_and_adult_journeys_may_be_auto_validated(
    engine: AsyncEngine, clean_content: None, band: str
) -> None:
    await _journey(engine, band, "library_auto")


@pytest.mark.parametrize("band", ["5-8", "9-12"])
async def test_no_ai_generation_jobs_for_under_13s(engine: AsyncEngine, clean_content: None, band: str) -> None:
    with pytest.raises(IntegrityError, match="generation_jobs_not_under13"):
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO studio.generation_jobs (requested_topic, language, age_band) "
                    "VALUES ('volcanoes', 'en', :band)"
                ),
                {"band": band},
            )


async def test_teens_can_still_request_generation(engine: AsyncEngine, clean_content: None) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO studio.generation_jobs (requested_topic, language, age_band) "
                "VALUES ('volcanoes', 'en', '13-17')"
            )
        )


async def test_review_sampling_queues_auto_content_once(engine: AsyncEngine, clean_content: None) -> None:
    auto = await _journey(engine, "13-17", "library_auto")
    await _journey(engine, "9-12", "library_reviewed")  # reviewed content is not sampled
    async with engine.begin() as conn:
        assert (await conn.execute(text("SELECT content.queue_review_samples(0)"))).scalar_one() == 0
        assert (await conn.execute(text("SELECT content.queue_review_samples(1)"))).scalar_one() == 1
        assert (await conn.execute(text("SELECT content.queue_review_samples(1)"))).scalar_one() == 0  # once only
    row_journey = await _scalar(
        engine, "SELECT journey_id::text FROM content.review_tasks WHERE reason = 'quality_sample'"
    )
    assert row_journey == auto

    async with engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE content.review_tasks SET status = 'rejected', decided_at = now() WHERE reason = 'quality_sample'"
            )
        )
    assert await _scalar(engine, "SELECT error_rate FROM content.quality_sample_stats") == 1


async def test_nightly_job_runs_the_sampling(engine: AsyncEngine, clean_content: None) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE platform.config SET value = '1' WHERE key = 'review.sample_rate.library_auto'"))
    try:
        await _journey(engine, "18+", "library_auto")
        result = await run_nightly(engine)
        assert result.review_samples_queued == 1
    finally:
        async with engine.begin() as conn:
            await conn.execute(
                text("UPDATE platform.config SET value = '0.05' WHERE key = 'review.sample_rate.library_auto'")
            )


async def test_9_12_quota_config_is_zero(engine: AsyncEngine, clean_db: dict[str, str]) -> None:
    for key in ("quota.followups.9-12.default", "quota.followups.9-12.max", "quota.generations.9-12"):
        assert await _scalar(engine, "SELECT value #>> '{}' FROM platform.config WHERE key = :k", k=key) == "0"


@pytest.mark.needs_real_postgres
async def test_database_refuses_followups_for_under_13s(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, engine: AsyncEngine
) -> None:
    """Backstop trigger: even if the API forgot the rule, a 9–12 follow-up can't be stored."""
    await login(client, sms)
    child = (await post(client, "/api/v1/profiles/children", child_payload(notice_id))).json()
    assert child["band"] == "9-12"
    reviewed = await _journey(engine, "9-12", "library_reviewed")
    with pytest.raises(DBAPIError, match="under-13"):
        async with engine.begin() as conn:
            session_id = (
                await conn.execute(
                    text(
                        "INSERT INTO studio.journey_sessions (profile_id, journey_id, journey_version, language) "
                        "VALUES (:p, :j, 1, 'en') RETURNING id"
                    ),
                    {"p": child["id"], "j": reviewed},
                )
            ).scalar_one()
            await conn.execute(
                text(
                    "INSERT INTO studio.followups (session_id, profile_id, step, question, status, allowance_consumed) "
                    "VALUES (:s, :p, 1, 'why?', 'blocked', false)"
                ),
                {"s": session_id, "p": child["id"]},
            )
