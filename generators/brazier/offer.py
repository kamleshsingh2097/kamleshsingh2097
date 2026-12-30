"""Add a visitor's offering to the hearth state. Pure: no clock, file or network access.

The issue title ("hearth|moonpetal") is only matched against the ingredient list, never run or stored.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from .ingredients import parse
from .rules import _HANDLE, LIFETIME, VERSION, parse_state

PREFIX = "hearth"
DAILY_LIMIT = 3                     # offerings per visitor in any 24 hours; the owner is exempt
WINDOW = timedelta(hours=24)


@dataclass(frozen=True)
class Result:
    state: dict                     # new state with expired offerings removed
    # "added", "ignored" (not a hearth issue), "unknown" (ingredient), "bad-user",
    # "duplicate" (issue already recorded), "expired" or "limit"
    outcome: str
    ingredient: str | None = None


def add_offering(state: dict, title: str, user: str, issue: int, created_at: str,
                 now: datetime, owner: str | None = None) -> Result:
    """Apply one issue to the state. `created_at` is the issue's UTC time, `now` is timezone-aware.

    Feed issues oldest first, so the daily limit counts the earlier ones.
    Raises ValueError if the existing state, issue number or timestamp is malformed.
    """
    offerings = parse_state(state)
    live = [(raw, o) for raw, o in zip(state["offerings"], offerings) if now - o.at < LIFETIME]
    kept = {"version": VERSION, "offerings": [dict(raw) for raw, _ in live]}

    head, bar, name = title.partition("|")
    if not bar or head.strip().lower() != PREFIX:
        return Result(kept, "ignored")
    ingredient = parse(name)
    if ingredient is None:
        return Result(kept, "unknown")

    if not _HANDLE.fullmatch(user):     # bots such as "dependabot[bot]" are not valid handles
        return Result(kept, "bad-user", ingredient)
    entry = {"ingredient": ingredient, "by": user, "at": created_at, "issue": issue}
    new = parse_state({"version": VERSION, "offerings": [entry]})[0]

    if any(o.issue == issue for _, o in live):
        return Result(kept, "duplicate", ingredient)
    if now - new.at >= LIFETIME:
        return Result(kept, "expired", ingredient)

    exempt = owner is not None and user.lower() == owner.lower()
    recent = sum(o.by.lower() == user.lower() and timedelta(0) <= new.at - o.at < WINDOW
                 for _, o in live)
    if not exempt and recent >= DAILY_LIMIT:
        return Result(kept, "limit", ingredient)

    kept["offerings"].append(entry)
    return Result(kept, "added", ingredient)
