"""Draw the Instruments (toolbox) graphic (dark + light SVG) from toolbox.yaml.

    python -m generators.toolbox.toolbox

One self-contained horological index SVG per theme: a graduated vertical rail with
mint diamond nodes, Roman numerals, and engraved monospace entries separated by diamonds.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from ..theme import DARK, LIGHT, THEMES, Theme, esc

HERE = Path(__file__).parent
REPO_ROOT = HERE.parent.parent
CONFIG = HERE / "toolbox.yaml"

W = 900
NUM_X, RAIL_X, CAT_X = 48, 74, 92
TOOL_X, RIGHT = 246, 866
CHAR_W, SEP, LINE, TOP = 7.5, 20, 22, 90
MAX_NAME_LEN = 18

SERIF = "Georgia, 'Times New Roman', serif"
MONO = "ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace"

TOKENS = {
    "dark": {
        "bg_a": "#121622",
        "bg_b": "#182334",
        "border": "#2A3448",
        "line": "#8C9AB5",
        "metal": "#A9B0C2",
        "mint": "#4FE3A8",
        "title": "#F1E9DA",
        "sec": "#A9B4C8",
    },
    "light": {
        "bg_a": "#F6F3EE",
        "bg_b": "#ECE5DA",
        "border": "#D5CCBD",
        "line": "#857A69",
        "metal": "#3B3644",
        "mint": "#127A54",
        "title": "#26262F",
        "sec": "#5F584D",
    },
}

_ROMAN_PAIRS = (
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
    (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
    (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
)


def _roman(number: int) -> str:
    out = []
    for value, symbol in _ROMAN_PAIRS:
        while number >= value:
            out.append(symbol)
            number -= value
    return "".join(out)


def _text(
    x: float, y: float, content: str, fill: str, font: str, size: float,
    anchor: str = "start", length: float | None = None,
) -> str:
    attrs = [
        f'x="{x:g}"',
        f'y="{y:g}"',
        f'fill="{fill}"',
        f'font-family="{font}"',
        f'font-size="{size:g}"',
    ]
    if anchor != "start":
        attrs.append(f'text-anchor="{anchor}"')
    if length is not None:
        attrs.append(f'textLength="{length:.1f}"')
        attrs.append('lengthAdjust="spacing"')
    return f'<text {" ".join(attrs)}>{esc(content)}</text>'


def load_config(path: Path = CONFIG) -> dict:
    """Read and validate the YAML file."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return validate(data)


def validate(data: dict) -> dict:
    if not isinstance(data, dict) or not isinstance(data.get("groups"), list) or not data["groups"]:
        raise ValueError("toolbox.yaml needs a non-empty 'groups' list")
    max_item_w = RIGHT - TOOL_X
    for group in data["groups"]:
        name = group.get("name") if isinstance(group, dict) else None
        items = group.get("items") if isinstance(group, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Every group needs a name: {group!r}")
        if len(name) > MAX_NAME_LEN:
            raise ValueError(f"Group name '{name}' exceeds {MAX_NAME_LEN} characters")
        if not isinstance(items, list) or not items:
            raise ValueError(f"Group '{name}' needs at least one item")
        if any(not isinstance(item, str) or not item.strip() for item in items):
            raise ValueError(f"Group '{name}' has an item that is not plain text")
        if len(set(items)) != len(items):
            raise ValueError(f"Group '{name}' lists the same item twice")
        for item in items:
            if len(item) * CHAR_W > max_item_w:
                raise ValueError(f"Item '{item}' in group '{name}' is too wide for the panel")
    return data


def layout(groups: list[dict]) -> list[list[list[tuple[str, float, float]]]]:
    """For each group: wrapped lines of (label, x, width)."""
    placed = []
    for group in groups:
        lines: list[list[tuple[str, float, float]]] = [[]]
        x = float(TOOL_X)
        for item in group["items"]:
            width = len(item) * CHAR_W
            if lines[-1]:
                if x + SEP + width > RIGHT:
                    lines.append([])
                    x = float(TOOL_X)
                else:
                    x += SEP
            lines[-1].append((item, x, width))
            x += width
        placed.append(lines)
    return placed


def render(config: dict, theme: Theme) -> str:
    groups = config["groups"]
    placed = layout(groups)
    tok = TOKENS[theme.name]

    y = TOP
    row_meta: list[tuple[int, int, dict, list[list[tuple[str, float, float]]]]] = []
    for index, (group, lines) in enumerate(zip(groups, placed)):
        row_h = 22 + LINE * len(lines)
        row_meta.append((index, y, group, lines))
        y += row_h

    y_end = y
    height = y_end + 24

    title = config.get("title", "Instruments")
    subtitle = config.get("subtitle", "")
    names = "; ".join(f"{g['name']}: {', '.join(g['items'])}" for g in groups)

    top_ticks = "".join(
        f"M{620 + 6 * k} 24v{8 if k % 5 == 0 else 4}" for k in range(36)
    )
    rail_ticks = "".join(
        f"M{RAIL_X} {ry}h{-7 if k % 5 == 0 else -3.5}"
        for k, ry in enumerate(range(94, y_end - 3, 6))
    )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" role="img" aria-labelledby="t d">',
        f'<title id="t">{esc(title)}</title>',
        f'<desc id="d">{esc(names)}</desc>',
        "<defs>"
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{tok["bg_a"]}"/>'
        f'<stop offset="1" stop-color="{tok["bg_b"]}"/></linearGradient>'
        "</defs>",
        # Plate and corner brackets (line colour matches Commit Garden)
        f'<rect x="10.5" y="0.5" width="879" height="{height - 1}" rx="14" '
        f'fill="url(#bg)" stroke="{tok["border"]}" stroke-width="1"/>',
        f'<path d="M24 34V15h19 M857 15h19v19 M24 {height - 26}v19h19 M857 {height - 7}h19v-19" '
        f'fill="none" stroke="{tok["line"]}" stroke-width="0.8"/>',
        # Top-right degree ticks
        f'<path d="{top_ticks}" fill="none" stroke="{tok["line"]}" stroke-width="0.6" opacity="0.5"/>',
        # Header
        _text(34, 42, title, tok["title"], SERIF, 26),
        f'<path d="M35 51h56" fill="none" stroke="{tok["mint"]}" stroke-width="2"/>',

    ]
    if subtitle:
        parts.append(_text(34, 70, subtitle, tok["sec"], SERIF, 12))

    # Row rules and content
    node_ys: list[float] = []
    for index, row_y, group, lines in row_meta:
        base = row_y + 26
        node_ys.append(base - 4.5)

        if index:
            parts.append(
                f'<path d="M84 {row_y}H{RIGHT}" fill="none" stroke="{tok["border"]}" stroke-width="1"/>'
            )
        parts.append(_text(NUM_X, base, _roman(index + 1), tok["sec"], SERIF, 12, anchor="middle"))
        parts.append(_text(CAT_X, base, group["name"], tok["title"], SERIF, 15))

        seps = []
        for line_idx, line in enumerate(lines):
            ly = base + LINE * line_idx
            for item_idx, (label, x, width) in enumerate(line):
                if item_idx:
                    sx, sy = x - 10, ly - 4
                    seps.append(f"M{sx:.1f} {sy - 2:.1f}l2 2l-2 2l-2-2z")
                parts.append(_text(x, ly, label, tok["sec"], MONO, 12.5, length=width))
        if seps:
            parts.append(f'<path d="{"".join(seps)}" fill="{tok["line"]}"/>')

    # Vertical graduated rail, ticks, and diamond nodes
    parts.append(
        f'<path d="M{RAIL_X} 94V{y_end - 4}" fill="none" stroke="{tok["line"]}" stroke-width="0.8"/>'
    )
    parts.append(
        f'<path d="{rail_ticks}" fill="none" stroke="{tok["line"]}" stroke-width="0.6" opacity="0.65"/>'
    )
    knockouts = "".join(f"M{RAIL_X} {ny - 7:.1f}l7 7l-7 7l-7-7z" for ny in node_ys)
    diamonds = "".join(f"M{RAIL_X} {ny - 4.5:.1f}l4.5 4.5l-4.5 4.5l-4.5-4.5z" for ny in node_ys)
    parts.append(f'<path d="{knockouts}" fill="{tok["bg_a"]}"/>')
    parts.append(f'<path d="{diamonds}" fill="{tok["mint"]}"/>')

    parts.append("</svg>\n")
    return "".join(parts)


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
