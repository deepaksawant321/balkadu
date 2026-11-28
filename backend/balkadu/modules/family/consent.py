"""Verifiable parental consent (DPDP Rules, FR-M1-08).

The verification method is pluggable because counsel has not yet approved one
(Q-6). `declaration_v0` is a DEVELOPMENT placeholder: the parent proves control
of an adult account via phone OTP and declares guardianship. Configuration
refuses to start in production unless the method is listed as approved."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

REQUIRED_PURPOSES = frozenset({"learning_service", "parent_reports"})
OPTIONAL_PURPOSES = frozenset({"aggregate_improvement"})


@dataclass(frozen=True)
class VerificationResult:
    verified: bool
    method: str
    reference: str | None = None  # provider transaction id; never an identity document


class ConsentVerifier(Protocol):
    method: str

    async def verify(self, *, account_id: UUID, phone_verified: bool, declaration: bool) -> VerificationResult: ...


class DeclarationVerifierV0:
    method = "declaration_v0"

    async def verify(self, *, account_id: UUID, phone_verified: bool, declaration: bool) -> VerificationResult:
        return VerificationResult(verified=phone_verified and declaration, method=self.method)


def build_verifier(method: str) -> ConsentVerifier:
    if method == "declaration_v0":
        return DeclarationVerifierV0()
    raise ValueError(f"unknown consent method {method!r}")
