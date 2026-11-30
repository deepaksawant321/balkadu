"""Answer normalisation for fill-in items (LEARNING_INTELLIGENCE §6.1; PRD FR-M3-04). Pure.

Steps: Unicode NFC, Devanagari digits to ASCII, vulgar fractions to "a/b", whitespace collapsed,
case folded, a trailing unit stripped when it is the item's unit. Numbers accept Indian and
Western thousands separators, decimals, fractions and mixed numbers ("1 1/2").

Equivalent forms (2/4 for 1/2, 0.5 for 1/2) count only when the accepted list holds the marker
"=equiv". Expressions are compared as text without spaces: SymPy equivalence is not built yet."""

from __future__ import annotations

import re
import unicodedata
from fractions import Fraction

EQUIV_MARKER = "=equiv"
MAX_ANSWER_CHARS = 120

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_VULGAR = {"½": "1/2", "⅓": "1/3", "⅔": "2/3", "¼": "1/4", "¾": "3/4", "⅕": "1/5", "⅛": "1/8"}
_VULGAR_RE = re.compile(r"(\d?)([" + "".join(_VULGAR) + "])")
# 1,000 · 10,000 · 1,00,000 (Indian grouping) · 1,000,000; optional decimals
_GROUPED_RE = re.compile(r"^-?\d{1,3}(?:,\d{2})*,\d{3}(?:\.\d+)?$|^-?\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
_DECIMAL_RE = re.compile(r"^-?(?:\d+\.?\d*|\.\d+)$")
_FRACTION_RE = re.compile(r"^(-?)(?:(\d+)\s+)?(\d+)\s*/\s*(\d+)$")


def _vulgar(match: re.Match[str]) -> str:
    whole, glyph = match.group(1), _VULGAR[match.group(2)]
    return f"{whole} {glyph}" if whole else glyph


def normalise(raw: str, unit: str | None = None) -> str:
    s = unicodedata.normalize("NFC", raw).translate(_DEVANAGARI_DIGITS)
    s = _VULGAR_RE.sub(_vulgar, s)
    s = " ".join(s.split()).casefold()
    if unit:
        u = unit.casefold()
        if s.endswith(u) and s[: -len(u)].rstrip() and (s[: -len(u)][-1:].isdigit() or s[: -len(u)].endswith(" ")):
            s = s[: -len(u)].rstrip()
    return s


def parse_number(s: str) -> Fraction | None:
    """A number written as an integer, decimal, grouped number, fraction or mixed number."""
    s = s.strip()
    if not s or len(s) > 40:
        return None
    if _GROUPED_RE.match(s):
        s = s.replace(",", "")
    if _DECIMAL_RE.match(s):
        return Fraction(s)
    m = _FRACTION_RE.match(s)
    if m:
        sign, whole, num, den = m.groups()
        if int(den) == 0:
            return None
        value = int(whole or 0) + Fraction(int(num), int(den))
        return -value if sign else value
    return None


_OPERATOR_SPACE_RE = re.compile(r"\s*([/+\-*=^()×÷])\s*")


def _compact(s: str) -> str:
    """Drop spaces around operators only: "1 / 2" is "1/2", but "1 1/2" must not become "11/2"."""
    return _OPERATOR_SPACE_RE.sub(r"\1", s)


def answers_match(
    response: str,
    accepted: list[str],
    kind: str,
    *,
    tolerance: float | None = None,
    unit: str | None = None,
) -> bool:
    if len(response) > MAX_ANSWER_CHARS:
        return False
    equiv = EQUIV_MARKER in accepted
    answers = [normalise(a, unit) for a in accepted if a != EQUIV_MARKER]
    r = normalise(response, unit)
    if not r:
        return False
    if _compact(r) in {_compact(a) for a in answers}:
        return True
    if kind in ("integer", "decimal") or (kind == "fraction" and equiv):
        value = parse_number(r)
        if value is None:
            return False
        if kind == "integer" and value.denominator != 1:
            return False
        tol = Fraction(str(tolerance)) if (kind == "decimal" and tolerance) else Fraction(0)
        return any((a := parse_number(x)) is not None and abs(value - a) <= tol for x in answers)
    return False
