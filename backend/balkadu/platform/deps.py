"""Shared FastAPI dependencies: settings, DB session, key-value store."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.platform.config import Settings
from balkadu.platform.db import Database
from balkadu.platform.kv import KeyValueStore


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Database:
    return request.app.state.db


def get_kv(request: Request) -> KeyValueStore:
    return request.app.state.kv


async def get_session(db: Annotated[Database, Depends(get_db)]) -> AsyncIterator[AsyncSession]:
    async for session in db.session():
        yield session


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
# scope="function" runs the commit after the handler returns but BEFORE the response is
# sent, so a failed commit becomes a 500 instead of a false success (review F1). With the
# default "request" scope FastAPI commits after the client already has a 2xx.
SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]
KVDep = Annotated[KeyValueStore, Depends(get_kv)]
