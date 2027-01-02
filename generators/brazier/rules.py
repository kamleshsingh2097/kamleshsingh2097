"""Turn the hearth's state file into what the fire should look like. No rendering here.

state.json schema (version 1):

    {"version": 1,
     "offerings": [{"ingredient": "copper-dust",        # a key in INGREDIENTS
                    "by": "octocat",                    # GitHub handle
                    "at": "2026-12-29T10:15:00Z",       # UTC
                    "issue": 12}]}                      # issue number, unique
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .ingredients import INGREDIENTS

VERSION = 1
LIFETIME = timedelta(days=3)    # an offering is gone once it is this old
RUNES = 6
MAX_FLAMES = 3                  # two main colours and one flicker
DOUSER = "spring-water"

_HANDLE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")


@dataclass(frozen=True)
class Offering:
    ingredient: str
    by: str
    at: datetime
    issue: int


@dataclass(frozen=True)
class Fire:
    status: str                         # "burning", "doused" (steaming coals) or "cold"
    strength: float                     # 1.0 when burning, else 0.0
    flames: tuple[str, ...]             # up to 3 ingredient keys: main, second, flicker
    runes: tuple[str | None, ...]       # 6 keys, oldest first; None is a dark rune


def parse_state(data: dict) -> list[Offering]:
    """Validate a decoded state.json and return its offerings. Raises ValueError."""
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise ValueError(f"state must be an object with version {VERSION}")
    entries = data.get("offerings")
    if not isinstance(entries, list):
        raise ValueError("offerings must be a list")

    offerings, issues = [], set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("each offering must be an object")
        ingredient, by, at, issue = (entry.get(k) for k in ("ingredient", "by", "at", "issue"))
        if not isinstance(ingredient, str) or ingredient not in INGREDIENTS:
            raise ValueError(f"unknown ingredient: {ingredient!r}")
        if not isinstance(by, str) or not _HANDLE.fullmatch(by):
            raise ValueError(f"bad handle: {by!r}")
        if type(issue) is not int or issue < 1 or issue in issues:
            raise ValueError(f"bad or repeated issue number: {issue!r}")
        if not isinstance(at, str):
            raise ValueError(f"bad timestamp: {at!r}")
        when = datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        issues.add(issue)
        offerings.append(Offering(ingredient, by, when, issue))
    return offerings


def fuel_of(live: list[Offering]) -> list[Offering]:
    """The offerings after the latest spring water. `live` is oldest first."""
    fuel: list[Offering] = []
    for offering in live:
        if offering.ingredient == DOUSER:
            fuel.clear()
        else:
            fuel.append(offering)
    return fuel


def fire_from(offerings: list[Offering], now: datetime) -> Fire:
    """Work out the fire at `now` (timezone-aware). Pure: reads no clock or file."""
    live = sorted((o for o in offerings if timedelta(0) <= now - o.at < LIFETIME),
                  key=lambda o: (o.at, o.issue))

    shown = [o.ingredient for o in live[-RUNES:]]
    runes = tuple(shown + [None] * (RUNES - len(shown)))

    # Spring water douses everything before it: only later offerings are fuel.
    fuel = fuel_of(live)

    if not fuel:
        return Fire("doused" if live else "cold", 0.0, (), runes)

    counts = Counter(o.ingredient for o in fuel)
    newest = {o.ingredient: (o.at, o.issue) for o in fuel}
    ranked = sorted(counts, key=lambda k: (counts[k], newest[k]), reverse=True)
    return Fire("burning", 1.0, tuple(ranked[:MAX_FLAMES]), runes)
