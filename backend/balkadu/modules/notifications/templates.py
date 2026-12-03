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


@dataclass(frozen=True)
class WeeklyChild:
    """What the weekly report says about one child: plain values, already read from the database."""

    name: str
    mastered: list[str]
    journeys: int
    minutes: int
    topics: list[str]
    needs_help: list[str]
    flags: int
    starter: str | None  # a gentle suggestion when there was no activity


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def weekly_report(children: list[WeeklyChild], dashboard_url: str) -> Rendered:
    """FR-M6-04 / US-M6-01: highlights, where they are stuck, no guilt framing, opt-out in settings."""
    parts: list[str] = []
    for c in children:
        lines = [c.name]
        if c.journeys == 0 and not c.mastered:
            lines.append("  No lessons this week, and that is completely fine. Learning happens in its own time.")
            if c.starter:
                lines.append(f"  A good place to start together: {c.starter}.")
        else:
            lines.append(f"  Finished {_plural(c.journeys, 'lesson', 'lessons')} in about {c.minutes} minutes.")
            if c.mastered:
                lines.append(f"  Mastered: {', '.join(c.mastered)}.")
            if c.topics:
                lines.append(f"  Explored: {', '.join(c.topics)}.")
        if c.needs_help:
            lines.append(f"  Could use a little help with: {', '.join(c.needs_help)}.")
        if c.flags:
            lines.append("  There was a supportive message shown this week; you may want to check in gently.")
        parts.append("\n".join(lines))
    names = " and ".join(c.name for c in children[:2]) + (" and others" if len(children) > 2 else "")
    return Rendered(
        subject=f"This week with BALKADU: {names}",
        body=(
            "\n\n".join(parts)
            + f"\n\nSee the full picture: {dashboard_url}\n"
            + "\nTry this offline: ask your child to explain one thing they learned, as if you were the student.\n"
            + "\nYou can turn this email off any time in Settings, under Notifications.\n"
        ),
    )


TEMPLATES = {"safety_case.v1": _safety_case, "pin_lockout.v1": _pin_lockout}


def render(template: str, child_name: str) -> Rendered:
    return TEMPLATES[template](child_name)
