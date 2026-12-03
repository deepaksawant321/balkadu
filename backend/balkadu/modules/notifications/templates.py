"""Notification templates (FR-P9-01…03). Plain text, rendered at send time from identifiers.

English only until Hindi and Marathi texts are reviewed; a message in another locale is sent in
English. Wording rules: no loss-aversion or shaming (BR-RWD-5), and a safety message never
repeats what the child wrote (nothing of it is stored)."""

from __future__ import annotations

from dataclasses import dataclass

HELPLINES = "Tele-MANAS 14416 (free, 24 hours) or Childline 1098."


@dataclass(frozen=True)
class Rendered:
    subject: str
    body: str


def _safety_case(child: str) -> Rendered:
    return Rendered(
        subject=f"{child} may need your support",
        body=(
            f"While using BALKADU, {child} saw a supportive message because of a topic that may matter to them. "
            "We don't store what they wrote, and nothing here means something is wrong; "
            "it is worth a gentle, caring conversation.\n\n"
            f"If you or {child} want to talk to someone: {HELPLINES}\n"
        ),
    )


def _pin_lockout(child: str) -> Rendered:
    return Rendered(
        subject=f"Sign-in attempts for {child} were paused",
        body=(
            f"Several wrong PIN or password attempts were made for {child}'s BALKADU profile, so sign-in is paused "
            "for a few minutes. If this was not you or your child, you can reset the PIN from the family page.\n"
        ),
    )


TEMPLATES = {"safety_case.v1": _safety_case, "pin_lockout.v1": _pin_lockout}


def render(template: str, child_name: str) -> Rendered:
    return TEMPLATES[template](child_name)
