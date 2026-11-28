"""Cryptographic helpers. Never roll our own primitives: stdlib secrets/hmac/hashlib
and argon2-cffi only."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from uuid import UUID

import anyio
import anyio.to_thread
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# OWASP-recommended Argon2id parameters (m=19 MiB, t=2, p=1).
_hasher = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)


def new_session_token() -> str:
    """256-bit random token, URL-safe. Only its SHA-256 is stored."""
    return secrets.token_urlsafe(32)


def sha256(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


def hmac_sha256(key: str, value: str) -> bytes:
    return hmac.new(key.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).digest()


def hmac_hex(key: str, value: str) -> str:
    return hmac_sha256(key, value).hex()


def pseudonymous_ref(key: str, kind: str, entity_id: UUID) -> bytes:
    """Stable pseudonymous reference kept after erasure (consent evidence, safety cases)."""
    return hmac_sha256(key, f"{kind}:{entity_id}")


def constant_time_equal(a: str | bytes, b: str | bytes) -> bool:
    if isinstance(a, str):
        a = a.encode()
    if isinstance(b, str):
        b = b.encode()
    return hmac.compare_digest(a, b)


def new_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def new_csrf_token() -> str:
    return secrets.token_urlsafe(24)


def hash_secret(secret: str) -> str:
    """Argon2id hash for PINs and passwords."""
    return _hasher.hash(secret)


def verify_secret(stored_hash: str, secret: str) -> bool:
    try:
        return _hasher.verify(stored_hash, secret)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(stored_hash: str) -> bool:
    return _hasher.check_needs_rehash(stored_hash)


# Argon2id takes ~45 ms of CPU. Async handlers run it in worker threads, at most
# HASH_CONCURRENCY at a time, so a login flood cannot stall every other request (review F8).
HASH_CONCURRENCY = 4
_limiter: anyio.CapacityLimiter | None = None


def _hash_limiter() -> anyio.CapacityLimiter:
    global _limiter
    if _limiter is None:
        _limiter = anyio.CapacityLimiter(HASH_CONCURRENCY)
    return _limiter


async def hash_secret_async(secret: str) -> str:
    return await anyio.to_thread.run_sync(hash_secret, secret, limiter=_hash_limiter())


async def verify_secret_async(stored_hash: str, secret: str) -> bool:
    return await anyio.to_thread.run_sync(verify_secret, stored_hash, secret, limiter=_hash_limiter())
