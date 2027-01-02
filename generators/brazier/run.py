"""Workflow runner: add open hearth issues to the state, redraw the hearth, then answer the issues.

    python -m generators.brazier.run update --results results.json    (before the commit)
    python -m generators.brazier.run reply --results results.json     (after a successful push)

Needs GITHUB_TOKEN and GITHUB_REPOSITORY; `update` also reads REPO_OWNER. Issue text reaches
this script only as JSON from the API: it is never run, echoed back or written to a file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..divider.build import build as build_divider
from ..header.build import build as build_header
from .ingredients import INGREDIENTS
from .offer import DAILY_LIMIT, add_offering
from .rules import LIFETIME, VERSION, Fire, Offering, fire_from, fuel_of, parse_state

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                  # the profile repository
START, END = "<!-- hearth-image:start -->", "<!-- hearth-image:end -->"
STATUS_START, STATUS_END = "<!-- hearth-status:start -->", "<!-- hearth-status:end -->"
# a change to any of these changes the picture, so it gets a new file name
LOOK_FILES = ("render.py", "ingredients.py", "base1200.png")


def github_api(method: str, path: str, body: dict | None = None):
    """Call the GitHub REST API for this repository."""
    base = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    request = urllib.request.Request(
        f"{base}/repos/{os.environ['GITHUB_REPOSITORY']}{path}",
        data=None if body is None else json.dumps(body).encode(),
        method=method,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read()
    return json.loads(text) if text else None


def open_issues(api) -> list[dict]:
    """Every open issue (not pull requests), oldest first."""
    found, page = [], 1
    while True:
        batch = api("GET", f"/issues?state=open&sort=created&direction=asc&per_page=100&page={page}")
        found += [item for item in batch if "pull_request" not in item]
        if len(batch) < 100:
            return sorted(found, key=lambda i: (i["created_at"], i["number"]))
        page += 1


def apply_issues(state: dict, issues: list[dict], now: datetime, owner: str | None):
    """Feed the issues to add_offering. Returns the new state and the hearth issues to answer."""
    # start with a pass that only drops expired offerings, so this happens with no issues too
    state = add_offering(state, "", "", 0, "", now).state
    results = []
    for item in issues:
        result = add_offering(state, item.get("title") or "", (item.get("user") or {}).get("login") or "",
                              item["number"], item["created_at"], now, owner)
        state = result.state
        if result.outcome != "ignored":
            results.append({"issue": item["number"], "outcome": result.outcome,
                            "ingredient": result.ingredient})
    return state, results


def image_name(fire: Fire) -> str:
    """Named after everything that decides the picture, so an unchanged fire is not redrawn."""
    digest = hashlib.sha256(json.dumps([fire.status, fire.flames, fire.runes]).encode())
    for name in LOOK_FILES:
        digest.update((HERE / name).read_bytes())
    return f"hearth-{digest.hexdigest()[:10]}.webp"


def redraw(fire: Fire, assets: Path, render) -> str:
    """Make sure the picture for `fire` is the only hearth-*.webp in assets. Returns its name."""
    assets.mkdir(parents=True, exist_ok=True)
    target = assets / image_name(fire)
    if not target.exists():
        render(fire, target)
    for old in assets.glob("hearth-*.webp"):
        if old != target:
            old.unlink()
    return target.name


def link_image(readme: Path, name: str) -> bool:
    """Point the README's hearth image at `name`. Does nothing without the README or both markers."""
    if not readme.exists():
        return False
    text = readme.read_bytes().decode("utf-8")
    block = re.compile(f"({re.escape(START)}).*?({re.escape(END)})", re.DOTALL)
    image = (f'<img src="assets/{name}" width="100%" '
             'alt="The hearth: a painted clearing whose fire visitors feed">')
    new, count = block.subn(lambda m: m[1] + image + m[2], text, count=1)
    if not count or new == text:
        return False
    readme.write_bytes(new.encode("utf-8"))    # bytes, so line endings are left as they are
    return True


def status_line(offerings: list[Offering], now: datetime) -> str:
    """One line on the fire at `now`. Names no visitor."""
    live = sorted((o for o in offerings if timedelta(0) <= now - o.at < LIFETIME),
                  key=lambda o: (o.at, o.issue))
    if not live:
        return "<sub>🌑 Cold &nbsp;·&nbsp; Waiting for an offering</sub>"
    fire = fire_from(live, now)
    state = (f"🔥 Burning {INGREDIENTS[fire.flames[0]].word}" if fire.status == "burning"
             else "♨️ Doused")
    latest = INGREDIENTS[live[-1].ingredient].label.title()
    parts = [state, f"Latest: {latest}"]
    fuel = len(fuel_of(live))           # doused offerings are not counted
    if fuel:
        parts.append(f"{fuel} offering{'' if fuel == 1 else 's'} in the hearth")
    return f"<sub>{' &nbsp;·&nbsp; '.join(parts)}</sub>"


def link_status(readme: Path, line: str) -> bool:
    """Put `line` between the status markers. Does nothing without the README or both markers."""
    if not readme.exists():
        return False
    text = readme.read_bytes().decode("utf-8")
    block = re.compile(f"({re.escape(STATUS_START)}).*?({re.escape(STATUS_END)})", re.DOTALL)
    new, count = block.subn(lambda m: m[1] + line + m[2], text, count=1)
    if not count or new == text:
        return False
    readme.write_bytes(new.encode("utf-8"))    # bytes, so line endings are left as they are
    return True


def update(root: Path, issues: list[dict], now: datetime, owner: str | None, render) -> list[dict]:
    """Apply the issues, save the state, redraw and relink. Returns what to reply."""
    path = root / "assets" / "hearth-state.json"
    state = (json.loads(path.read_text(encoding="utf-8")) if path.exists()
             else {"version": VERSION, "offerings": []})
    state, results = apply_issues(state, issues, now, owner)
    offerings = parse_state(state)
    fire = fire_from(offerings, now)
    name = redraw(fire, path.parent, render)
    build_header(root, fire)
    build_divider(root, fire)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8", newline="\n")
    link_image(root / "README.md", name)
    link_status(root / "README.md", status_line(offerings, now))
    return results


def message(outcome: str, ingredient: str | None) -> str:
    """A fixed reply: nothing the visitor typed appears in it."""
    label = INGREDIENTS[ingredient].label if ingredient in INGREDIENTS else ""
    if outcome in ("added", "duplicate"):
        return f"Your {label} is in the hearth. Thank you for tending the fire!"
    if outcome == "limit":
        return (f"The hearth takes {DAILY_LIMIT} offerings per visitor in any 24 hours. "
                "Please come back later.")
    if outcome == "expired":
        return "This offering waited more than 3 days, so it was not added. Please send a new one."
    if outcome == "unknown":
        choices = ", ".join(i.label for i in INGREDIENTS.values())
        return f"The hearth does not know that ingredient. It takes: {choices}."
    return "This account cannot add offerings to the hearth."


def reply(results: list[dict], api) -> list[int]:
    """Comment on, close and lock each issue. Returns the issue numbers that failed."""
    failed = []
    for item in results:
        number, outcome = item["issue"], item["outcome"]
        try:
            api("POST", f"/issues/{number}/comments", {"body": message(outcome, item["ingredient"])})
            api("PATCH", f"/issues/{number}", {
                "state": "closed",
                "state_reason": "completed" if outcome in ("added", "duplicate") else "not_planned"})
            api("PUT", f"/issues/{number}/lock")
        except urllib.error.URLError as error:  # one bad issue must not stop the rest
            print(f"issue #{number}: {error}")
            failed.append(number)
    return failed


def main() -> None:
    cli = argparse.ArgumentParser(description="Run the hearth for the workflow.")
    cli.add_argument("step", choices=("update", "reply"))
    cli.add_argument("--results", type=Path, required=True)
    args = cli.parse_args()

    if args.step == "update":
        from .render import render      # numpy and friends are only needed here
        results = update(ROOT, open_issues(github_api), datetime.now(timezone.utc),
                         os.environ.get("REPO_OWNER"), render)
        args.results.write_text(json.dumps(results), encoding="utf-8")
        print(f"{len(results)} hearth issue(s) to answer")
    elif reply(json.loads(args.results.read_text(encoding="utf-8")), github_api):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
