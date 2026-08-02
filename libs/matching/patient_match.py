"""Patient matching helpers — Phase 3.

Implements the find-or-create matching rules from architecture §5.4:
primary match on last name + date of birth + sex, with first-name fuzzy tiebreaker.
"""

from __future__ import annotations

from datetime import date
from typing import Literal


def _levenshtein(a: str, b: str) -> int:
    """Return edit distance between two strings (used for first-name fuzzy match)."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def normalize_last_name(name: str) -> str:
    """Normalize last name for case-insensitive exact matching."""
    return name.strip().lower()


def primary_key(last_name: str, dob: date, sex: str) -> tuple[str, str, str]:
    """Build the primary match key used to find existing patients."""
    return normalize_last_name(last_name), dob.isoformat(), sex


def first_name_matches(candidate: str, target: str, max_distance: int = 2) -> bool:
    """Return True when first names are equal or within Levenshtein distance."""
    a = candidate.strip().lower()
    b = target.strip().lower()
    return _levenshtein(a, b) <= max_distance
