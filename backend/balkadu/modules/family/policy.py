"""Band rules for profiles (PRD §4.1, FR-M1-10). Pure functions."""

from __future__ import annotations

from dataclasses import dataclass

ACCESS_MODES_BY_BAND: dict[str, frozenset[str]] = {
    "5-8": frozenset({"child_mode"}),
    "9-12": frozenset({"child_mode", "pin_login"}),
    "13-17": frozenset({"child_mode", "teen_login"}),
}

CREDENTIAL_KIND_BY_MODE = {"pin_login": "pin", "teen_login": "password"}


@dataclass(frozen=True)
class ControlDefaults:
    daily_time_limit_min: int | None
    ai_followups_per_day: int
    generations_enabled: bool
    generations_per_day: int


# Under-13s see only human-reviewed library content and get no AI free text in the MVP
# (review F5, D-012). The database refuses follow-ups and generation jobs for them too.
UNDER_13_BANDS = frozenset({"5-8", "9-12"})

DEFAULT_CONTROLS: dict[str, ControlDefaults] = {
    "5-8": ControlDefaults(30, 0, False, 0),  # no free text, reviewed library only
    "9-12": ControlDefaults(60, 0, False, 0),  # reviewed library only (D-012)
    "13-17": ControlDefaults(None, 5, True, 3),
}


@dataclass(frozen=True)
class BandCaps:
    """Upper limits a parent may set (BR-AI-1). The controls endpoint (FR-M7-01) must clamp to these."""

    max_followups_per_day: int
    generations_allowed: bool
    max_generations_per_day: int


BAND_CAPS: dict[str, BandCaps] = {
    "5-8": BandCaps(0, False, 0),
    "9-12": BandCaps(0, False, 0),
    "13-17": BandCaps(15, True, 5),
}


def ai_free_text_allowed(band: str) -> bool:
    """Whether a learner in this band may type questions to the AI or request new journeys."""
    return band not in UNDER_13_BANDS


def validate_secret_for_kind(kind: str, secret: str) -> str | None:
    """Return an error code, or None when the secret is acceptable."""
    if kind == "pin":
        if not (secret.isdigit() and len(secret) == 6):
            return "pin_format"
        if len(set(secret)) == 1 or secret in {"123456", "654321", "012345", "123123"}:
            return "pin_too_simple"
        return None
    if len(secret) < 8:
        return "password_too_short"
    if secret.isdigit() or secret.isalpha():
        return "password_too_simple"
    return None
