"""Audit log writer (platform.audit_log is append-only; FR-P3-05, PERM-2).

Only pseudonymous identifiers and reason codes go here: never names, contact
details or free text."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

ActorType = Literal["account", "staff", "system", "job"]

_INSERT = text(
    """
    INSERT INTO platform.audit_log (actor_type, actor_ref, action, resource_type, resource_ref,
                                    reason_code, request_id, metadata)
    VALUES (:actor_type, :actor_ref, :action, :resource_type, :resource_ref,
            :reason_code, :request_id, CAST(:metadata AS jsonb))
    """
)


async def audit(
    session: AsyncSession,
    *,
    actor_type: ActorType,
    actor_ref: UUID | None,
    action: str,
    resource_type: str,
    resource_ref: UUID | None,
    reason_code: str | None = None,
    request_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    import json

    await session.execute(
        _INSERT,
        {
            "actor_type": actor_type,
            "actor_ref": actor_ref,
            "action": action,
            "resource_type": resource_type,
            "resource_ref": resource_ref,
            "reason_code": reason_code,
            "request_id": request_id,
            "metadata": json.dumps(metadata or {}),
        },
    )
