"""Draw the toolbox graphic (dark + light SVG) from toolbox.yaml.

    python -m generators.toolbox.toolbox

One self-contained SVG per theme: a labelled row of "chips" per group, wrapped to
the panel width. No logo services, no per-badge network requests.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from ..theme import DARK, FONT, LIGHT, THEMES, Theme, esc, text

HERE = Path(__file__).parent
REPO_ROOT = HERE.parent.parent
CONFIG = HERE / "toolbox.yaml"

W = 900
MARGIN = 28
LABEL_W = 150
CHIP_X = MARGIN + LABEL_W
CHIP_H = 26
GAP = 8
ROW_PAD = 14
CHAR_W = 7.4            # width reserved per character at 12px; labels are fitted to it
CHIP_PAD = 36           # 22px before the text (dot) + 14px after it
TOP = 78

# one accent colour per group, cycled
ACCENTS = {
    "dark": ["#88C0D0", "#A3BE8C", "#B48EAD", "#EBCB8B", "#D08770", "#81A1C1", "#BF616A", "#8FBCBB"],
    "light": ["#2F7F95", "#4F7A43", "#80618D", "#916B24", "#B5573D", "#426E91", "#A34E5A", "#3F7F7C"],
}
CHIP_FILL = {"dark": "#3B4252", "light": "#E5E9F0"}


def load_config(path: Path = CONFIG) -> dict:
    """Read and validate the YAML file."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return validate(data)


def validate(data: dict) -> dict:
    if not isinstance(data, dict) or not isinstance(data.get("groups"), list) or not data["groups"]:
        raise ValueError("toolbox.yaml needs a non-empty 'groups' list")
    for group in data["groups"]:
        name = group.get("name") if isinstance(group, dict) else None
        items = group.get("items") if isinstance(group, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Every group needs a name: {group!r}")
        if not isinstance(items, list) or not items:
            raise ValueError(f"Group '{name}' needs at least one item")
        if any(not isinstance(item, str) or not item.strip() for item in items):
            raise ValueError(f"Group '{name}' has an item that is not plain text")
        if len(set(items)) != len(items):
            raise ValueError(f"Group '{name}' lists the same item twice")
    return data


def chip_width(label: str) -> float:
    return len(label) * CHAR_W + CHIP_PAD


def layout(groups: list[dict]) -> list[list[list[tuple[str, float, float]]]]:
    """For each group: rows of (label, x_offset, width), wrapped to the panel width."""
    limit = W - MARGIN - CHIP_X
    placed = []
    for group in groups:
        rows: list[list[tuple[str, float, float]]] = [[]]
        cursor = 0.0
        for item in group["items"]:
            width = chip_width(item)
            if cursor and cursor + width > limit:
                rows.append([])
                cursor = 0.0
            rows[-1].append((item, cursor, width))
            cursor += width + GAP
        placed.append(rows)
    return placed


def render(config: dict, theme: Theme) -> str:
    groups = config["groups"]
    placed = layout(groups)
    accents = ACCENTS[theme.name]
    parts: list[str] = []

    y = TOP
    for index, (group, rows) in enumerate(zip(groups, placed)):
        accent = accents[index % len(accents)]
        block_h = len(rows) * (CHIP_H + GAP) - GAP
        if index:
            parts.append(f'<line x1="{MARGIN}" x2="{W - MARGIN}" y1="{y - ROW_PAD / 2:.1f}" '
                         f'y2="{y - ROW_PAD / 2:.1f}" stroke="{theme.border}" stroke-width="1"/>')
        parts.append(text(MARGIN, y + CHIP_H / 2 + 4, group["name"], accent, 12, weight="bold"))
        for r, row in enumerate(rows):
            ry = y + r * (CHIP_H + GAP)
            for label, dx, width in row:
                x = CHIP_X + dx
                parts.append(
                    f'<g><rect x="{x:.1f}" y="{ry:.1f}" width="{width:.1f}" height="{CHIP_H}" rx="13" '
                    f'fill="{CHIP_FILL[theme.name]}" stroke="{accent}" stroke-opacity="0.55"/>'
                    f'<circle cx="{x + 12:.1f}" cy="{ry + CHIP_H / 2:.1f}" r="3" fill="{accent}"/>'
                    + text(x + 22, ry + CHIP_H / 2 + 4, label, theme.text, 12, length=len(label) * CHAR_W)
                    + "</g>"
                )
        y += block_h + ROW_PAD * 2

    height = int(y - ROW_PAD + 18)
    title = config.get("title", "Toolbox")
    subtitle = config.get("subtitle", "")
    header = [
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{height - 1}" rx="14" fill="{theme.bg}" stroke="{theme.border}"/>',
        text(MARGIN, 38, title, theme.text, 18, weight="bold"),
    ]
    if subtitle:
        header.append(text(MARGIN, 58, subtitle, theme.muted, 11))

    names = "; ".join(f"{g['name']}: {', '.join(g['items'])}" for g in groups)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" '
        f'role="img" aria-labelledby="t d" font-family="{FONT}">'
        f'<title id="t">{esc(title)}</title><desc id="d">{esc(names)}</desc>'
        + "".join(header) + "".join(parts) + "</svg>\n"
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "assets" / "toolbox")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    args.out.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        path = args.out / f"toolbox-{theme.name}.svg"
        path.write_text(render(config, theme), encoding="utf-8")
        print(f"wrote {path} ({path.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
