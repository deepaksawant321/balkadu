"""Band rules for profiles (PRD §4.1, FR-M1-10). Pure functions.

This module is the ONLY source of per-band defaults, caps and quotas (review F11). They
used to be seeded in platform.config as well; migration 0013 removed those rows so the two
copies can't drift apart. Change a value here, in version control, with its test."""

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
    """What a parent may set for a child in this band (BR-AI-1, PRD §4.1).
    `validate_controls` enforces these; the controls endpoint (FR-M7-01) must call it."""

    max_followups_per_day: int
    generations_allowed: bool
    max_generations_per_day: int
    min_time_limit_min: int
    max_time_limit_min: int
    time_limit_required: bool  # False: "no daily limit" (None) is allowed


BAND_CAPS: dict[str, BandCaps] = {
    "5-8": BandCaps(0, False, 0, 10, 90, True),
    "9-12": BandCaps(0, False, 0, 15, 180, True),
    # 10–240 is the database's own range for daily_time_limit_min.
    "13-17": BandCaps(15, True, 5, 10, 240, False),
}


# Topic categories a parent may block (FR-M7-01, US-M4-03). [A] An MVP list pending the
# content taxonomy (Q-19): content will be tagged with these codes, and recommendations,
# search and the catalogue will skip a child's blocked ones. Adding a code is safe;
# removing one needs a migration of stored child_controls.blocked_categories.
BLOCKABLE_CATEGORIES: tuple[str, ...] = (
    "war_and_conflict",
    "crime_and_law",
    "natural_disasters",
    "human_body_and_health",
    "religion_and_mythology",
    "politics_and_current_affairs",
    "scary_and_supernatural",
    "money_and_business",
)

# Conversation review lets a parent read a teen's AI conversations (FR-M6-03). Under-13s
# have no AI conversations in the MVP (D-012), so the switch exists for 13-17 only.
CONVERSATION_REVIEW_BANDS = frozenset({"13-17"})


@dataclass(frozen=True)
class AdultQuotas:
    followups_per_day_free: int
    generations_per_day: int


ADULT_QUOTAS = AdultQuotas(followups_per_day_free=5, generations_per_day=3)


def validate_controls(
    band: str,
    *,
    daily_time_limit_min: int | None,
    ai_followups_per_day: int,
    generations_enabled: bool,
    generations_per_day: int,
    blocked_categories: tuple[str, ...] | list[str] = (),
    conversation_review: bool = False,
) -> str | None:
    """Return an error code if these controls break the band's caps, else None."""
    caps = BAND_CAPS[band]
    if daily_time_limit_min is None:
        if caps.time_limit_required:
            return "time_limit_required"
    elif not caps.min_time_limit_min <= daily_time_limit_min <= caps.max_time_limit_min:
        return "time_limit_out_of_range"
    if not 0 <= ai_followups_per_day <= caps.max_followups_per_day:
        return "followups_over_cap"
    if generations_enabled and not caps.generations_allowed:
        return "generations_not_allowed"
    if not 0 <= generations_per_day <= caps.max_generations_per_day:
        return "generations_over_cap"
    if any(c not in BLOCKABLE_CATEGORIES for c in blocked_categories):
        return "category_unknown"
    if conversation_review and band not in CONVERSATION_REVIEW_BANDS:
        return "conversation_review_not_available"
    return None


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
