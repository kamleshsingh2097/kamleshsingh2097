"""Contribution history for the commit tree, grouped into season-years.

A *season-year* follows UTC months in the Northern Hemisphere:
winter = Dec-Feb (December belongs to the *next* year's winter), spring = Mar-May,
summer = Jun-Aug, autumn = Sep-Nov.

For every season we store only two numbers:
  public  - commits in public repositories
  private - contributions GitHub does not let a viewer see in detail
            (private-repo commits plus GitHub's "restricted contributions" count)

Repository names of private work are never requested and never stored.
Note GitHub's restricted count covers *all* private contribution types
(commits, issues, pull requests, reviews), so we call it "private contributions".
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

SEASONS = ("winter", "spring", "summer", "autumn")
HISTORY_PATH = Path(__file__).with_name("history.json")
API_URL = "https://api.github.com/graphql"

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    createdAt
    contributionsCollection(from: $from, to: $to) {
      restrictedContributionsCount
      totalCommitContributions
      commitContributionsByRepository(maxRepositories: 100) {
        repository { isPrivate }
        contributions { totalCount }
      }
    }
  }
}
"""

CREATED_QUERY = "query($login: String!) { user(login: $login) { createdAt } }"


# --------------------------------------------------------------------- seasons

def season_for(day: date) -> tuple[int, str]:
    """Return the (season-year, season) a calendar date belongs to."""
    month = day.month
    if month == 12:
        return day.year + 1, "winter"
    if month <= 2:
        return day.year, "winter"
    if month <= 5:
        return day.year, "spring"
    if month <= 8:
        return day.year, "summer"
    return day.year, "autumn"


def season_start(year: int, season: str) -> datetime:
    """First instant (UTC) of a season-year's season."""
    if season == "winter":
        return datetime(year - 1, 12, 1, tzinfo=timezone.utc)
    month = {"spring": 3, "summer": 6, "autumn": 9}[season]
    return datetime(year, month, 1, tzinfo=timezone.utc)


def season_end(year: int, season: str) -> datetime:
    """First instant (UTC) *after* a season-year's season."""
    following = SEASONS[(SEASONS.index(season) + 1) % 4]
    following_year = year + 1 if season == "autumn" else year
    return season_start(following_year, following)


def _iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _empty_year() -> dict:
    return {s: {"public": 0, "private": 0, "repos": 0} for s in SEASONS}


# ---------------------------------------------------------------------- GitHub

def find_token() -> str:
    """Token from GARDEN_TOKEN, GH_TOKEN, GITHUB_TOKEN, or the gh CLI."""
    for name in ("GARDEN_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(name):
            return os.environ[name]
    try:
        result = subprocess.run(["gh", "auth", "token"], capture_output=True,
                                text=True, check=True)
        if result.stdout.strip():
            return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    raise RuntimeError(
        "No GitHub token found. Set GARDEN_TOKEN (a personal access token with "
        "read:user) or log in with `gh auth login`."
    )


def github_graphql(query: str, variables: dict, token: str | None = None) -> dict:
    """POST one GraphQL query and return its `data` object (3 tries)."""
    token = token or find_token()
    body = json.dumps({"query": query, "variables": variables}).encode()
    request = urllib.request.Request(API_URL, data=body, headers={
        "Authorization": f"bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "commit-garden",
    })
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
            break
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            time.sleep(2 * (attempt + 1))
    else:
        raise RuntimeError(f"GitHub request failed: {last_error}")
    if payload.get("errors"):
        raise RuntimeError(f"GitHub query failed: {payload['errors']}")
    return payload["data"]


def _parse_window(user: dict) -> tuple[dict, dict]:
    """Turn one contributionsCollection into ({public, private, repos}, raw numbers).

    GitHub can report private work in two different ways depending on who is asking and
    which token scopes they have, so we read both and keep the larger:
      * commits in private repos the token can see, plus `restrictedContributionsCount`
      * all commits GitHub counted, minus the commits in public repos
    The raw numbers are returned too so they can be logged (counts only, no names).
    """
    collection = user["contributionsCollection"]
    by_repo = collection["commitContributionsByRepository"]
    if len(by_repo) >= 100:
        raise RuntimeError(
            "A single season has 100+ repositories; GitHub would truncate the "
            "list. Refusing to publish an incomplete tree."
        )
    public = private_repos = repos = 0
    for entry in by_repo:
        count = entry["contributions"]["totalCount"]
        if entry["repository"]["isPrivate"]:
            private_repos += count    # counted, name never requested
        else:
            public += count
            repos += 1
    restricted = collection.get("restrictedContributionsCount", 0)
    total = collection.get("totalCommitContributions", 0)
    private = max(private_repos + restricted, max(total - public, 0))
    raw = {"public": public, "private_repos": private_repos,
           "restricted": restricted, "total_commits": total}
    return {"public": public, "private": private, "repos": repos}, raw


def collect_history(login: str, now: datetime | None = None,
                    graphql: Callable[[str, dict], dict] | None = None,
                    log: Callable[[str], None] = print) -> dict:
    """Fetch season-by-season counts for `login` from account creation until now.

    `log` receives one counts-only line per active season, which makes it easy to see in
    the Actions log what GitHub actually returned.
    """
    graphql = graphql or github_graphql
    now = now or datetime.now(timezone.utc)

    created_text = graphql(CREATED_QUERY, {"login": login})["user"]["createdAt"]
    created = datetime.fromisoformat(created_text.replace("Z", "+00:00"))

    first_year, first_season = season_for(created.date())
    last_year, last_season = season_for(now.date())
    years = {y: _empty_year() for y in range(first_year, last_year + 1)}

    for year in range(first_year, last_year + 1):
        for season in SEASONS:
            if (year, SEASONS.index(season)) < (first_year, SEASONS.index(first_season)):
                continue
            if (year, SEASONS.index(season)) > (last_year, SEASONS.index(last_season)):
                continue
            start = max(season_start(year, season), created)
            end = min(season_end(year, season) - timedelta(seconds=1), now)
            if start > end:
                continue
            data = graphql(QUERY, {"login": login, "from": _iso(start), "to": _iso(end)})
            counts, raw = _parse_window(data["user"])
            years[year][season] = counts
            if any(raw.values()):
                log(f"{year} {season}: public={raw['public']} "
                    f"private-repo={raw['private_repos']} restricted={raw['restricted']} "
                    f"all-commits={raw['total_commits']} -> private={counts['private']}")

    return {
        "login": login,
        "through": now.date().isoformat(),
        "source": "GitHub contribution counts: public commits plus private contribution counts",
        "years": [{"year": y, "seasons": years[y]} for y in sorted(years)],
    }


# ----------------------------------------------------------------- persistence

def validate_history(history: dict) -> None:
    """Raise ValueError when a history document is malformed."""
    years = history.get("years")
    if not years:
        raise ValueError("History has no season-years")
    numbers = [entry["year"] for entry in years]
    if any(not isinstance(n, int) for n in numbers):
        raise ValueError("Season-years must be integers")
    if numbers != sorted(set(numbers)):
        raise ValueError("Season-years must be strictly increasing")
    for entry in years:
        if set(entry["seasons"]) != set(SEASONS):
            raise ValueError(f"Season-year {entry['year']} needs all four seasons")
        for season, counts in entry["seasons"].items():
            for key in ("public", "private"):
                value = counts.get(key)
                if not isinstance(value, int) or value < 0:
                    raise ValueError(f"Bad {key} count in {season} {entry['year']}")


def save_history(history: dict, path: Path = HISTORY_PATH) -> None:
    validate_history(history)
    path.write_text(json.dumps(history, indent=1) + "\n", encoding="utf-8")


def load_history(path: Path = HISTORY_PATH) -> dict:
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Create it with: python -m generators.build_garden --refresh-history"
        )
    history = json.loads(path.read_text(encoding="utf-8"))
    validate_history(history)
    return history


def same_counts(a: dict, b: dict) -> bool:
    """True when two histories hold identical season counts (the 'through' date is ignored)."""
    return a.get("years") == b.get("years")


def totals(history: dict) -> tuple[int, int]:
    """(public, private) totals over the whole history."""
    public = private = 0
    for entry in history["years"]:
        for counts in entry["seasons"].values():
            public += counts["public"]
            private += counts["private"]
    return public, private


def summary(history: dict) -> str:
    """One-line credit text shown under the tree."""
    public, private = totals(history)
    first, last = history["years"][0]["year"], history["years"][-1]["year"]
    span = f"{first}-{last} season-years"
    if private:
        return f"{public:,} public + {private:,} private contributions | {span}"
    return f"{public:,} public contributions | {span}"


# ------------------------------------------------------------------- test data

def mock_history(seed: int = 7) -> dict:
    """Plausible fake history for previews and tests (no network needed)."""
    rng = random.Random(seed)
    years = []
    for year in range(2021, 2028):
        seasons = _empty_year()
        if year == 2021:            # an empty year -> a knot on the trunk
            years.append({"year": year, "seasons": seasons})
            continue
        for index, season in enumerate(SEASONS):
            if year == 2027 and index > 0:   # in-progress winter only
                continue
            if rng.random() < 0.25:
                continue
            public = int(rng.lognormvariate(3.1, 0.9)) if rng.random() < 0.85 else 0
            private = int(rng.lognormvariate(3.6, 1.0)) if rng.random() < 0.7 else 0
            seasons[season] = {"public": public, "private": private,
                               "repos": min(public, rng.randint(1, 4))}
        years.append({"year": year, "seasons": seasons})
    return {"login": "example", "through": "2026-12-18",
            "source": "mock data", "years": years}
