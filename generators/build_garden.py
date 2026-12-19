"""Build the commit-tree images.

Run from the repository root:

    python -m generators.build_garden --refresh-history   # fetch counts, then render
    python -m generators.build_garden                     # render from the cached history.json
    python -m generators.build_garden --mock --out /tmp/preview   # sample data, no network

Refreshing needs a token: set GARDEN_TOKEN (a personal access token with
`read:user`) or be logged in with `gh auth login`. The default GITHUB_TOKEN of a
workflow cannot read your private contribution counts, so the nightly workflow
should use a personal token stored as a repository secret.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from .garden import history as hist
from .garden import tree
from .theme import THEMES

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOGIN = os.environ.get("GARDEN_LOGIN", "kamleshsingh2097")


def render_all(history: dict, out_dir: Path) -> list[Path]:
    """Write garden-dark.svg and garden-light.svg into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for theme in THEMES:
        path = out_dir / f"garden-{theme.name}.svg"
        path.write_text(tree.render(history, theme), encoding="utf-8")
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--login", default=DEFAULT_LOGIN, help="GitHub username")
    parser.add_argument("--refresh-history", action="store_true",
                        help="fetch fresh counts from GitHub and cache them")
    parser.add_argument("--mock", action="store_true", help="use sample data (no network)")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "assets" / "garden",
                        help="folder for the generated SVGs")
    args = parser.parse_args(argv)

    if args.mock:
        history = hist.mock_history()
    elif args.refresh_history:
        history = hist.collect_history(args.login)
        cached = hist.load_history() if hist.HISTORY_PATH.exists() else None
        if cached and hist.same_counts(cached, history):
            history = cached            # nothing new: keep the file byte-identical, no commit
            print("counts unchanged")
        else:
            hist.save_history(history)
    else:
        history = hist.load_history()

    for path in render_all(history, args.out):
        print(f"wrote {path} ({path.stat().st_size / 1024:.0f} KB)")
    print(hist.summary(history))


if __name__ == "__main__":
    main()
