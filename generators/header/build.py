"""Draw the name banner (dark + light SVG) in the colour of the hearth's main flame.

    python -m generators.header.build

A hearth dial on the left, the name beside it, a crescent moon and sparkles on the right.
The dial's flame core and orbiting dot take the colour of the fire in assets/hearth-state.json.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..brazier.rules import VERSION, Fire, fire_from, parse_state

REPO_ROOT = Path(__file__).resolve().parents[2]

W, H = 880, 128
NAME = "Kamlesh Singh"
FONT = "Georgia, 'Times New Roman', serif"
CX, CY = 72, 64                 # centre of the dial
TICKS = 16


@dataclass(frozen=True)
class Palette:
    name: str
    top: str                    # gradient, top left
    bottom: str                 # gradient, bottom right
    text: str
    ring: str                   # dial lines
    border: str
    sky: str                    # moon and sparkles
    doused: str                 # accent when spring water has put the fire out
    cold: str                   # accent when nothing is in the hearth


DARK = Palette("dark", top="#121622", bottom="#182334", text="#F1E9DA", ring="#5B667A",
               border="#2A3448", sky="#D9D2C3", doused="#8FA6C0", cold="#737B8C")
LIGHT = Palette("light", top="#F6F3EE", bottom="#ECE5DA", text="#26262F", ring="#A89F91",
                border="#D5CCBD", sky="#8C8272", doused="#4F6680", cold="#6E6A66")
PALETTES = (DARK, LIGHT)

# flame accent per ingredient; the light tints are darker so they stay legible on stone
ACCENTS = {
    "dark": {"copper-dust": "#4FE3A8", "moonpetal": "#B999F2", "pinecone": "#FFC845",
             "silverleaf": "#FFF0B5", "frostroot": "#7CC8EE", "dragon-scale": "#E5483F",
             "elderwood": "#D9923A", "spring-water": DARK.doused},
    "light": {"copper-dust": "#127A54", "moonpetal": "#6A4BB3", "pinecone": "#B35000",
              "silverleaf": "#7A6410", "frostroot": "#1A6E9C", "dragon-scale": "#A8202A",
              "elderwood": "#80481A", "spring-water": LIGHT.doused},
}

FLAME = ("M72 42C75 49 83 53 83 60C83 66 78 69 72 69C66 69 61 66 61 60"
         "C61 55 65 52 66 48C68 51 70 51 72 42Z")
FLAME_CORE = "M72 55C73.5 59 77 60.5 77 63.5C77 66 74.5 67 72 67C69.5 67 67 66 67 63.5C67 60.5 70.5 59 72 55Z"
BOWL = "M56 71H88L82 79H62Z"
LEGS = "M63 79L59 87M72 79V86M81 79L85 87"
MOON = "M798 41A16 16 0 1 0 808 66A15 15 0 0 1 798 41Z"
SPARKLES = ((752, 40, 5), (826, 88, 4), (724, 82, 3))     # x, y, radius


def accent(palette: Palette, fire: Fire) -> str:
    """The colour of the main flame, or a muted tone when nothing burns."""
    if fire.status == "burning":
        return ACCENTS[palette.name][fire.flames[0]]
    return palette.doused if fire.status == "doused" else palette.cold


def _line(d: str, colour: str, width: float, extra: str = "") -> str:
    return (f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round"{extra}/>')


def _ring(radius: int, colour: str, extra: str = "") -> str:
    return (f'<circle cx="{CX}" cy="{CY}" r="{radius}" fill="none" stroke="{colour}" '
            f'stroke-width="1"{extra}/>')


def _ticks() -> str:
    """Short radial marks, like a ring of standing stones seen from above."""
    marks = []
    for i in range(TICKS):
        x, y = math.cos(math.tau * i / TICKS), math.sin(math.tau * i / TICKS)
        marks.append(f"M{CX + 37 * x:.2f} {CY + 37 * y:.2f}L{CX + 42 * x:.2f} {CY + 42 * y:.2f}")
    return "".join(marks)


def _sparkle(x: int, y: int, r: int) -> str:
    return (f"M{x} {y - r}Q{x} {y} {x + r} {y}Q{x} {y} {x} {y + r}"
            f"Q{x} {y} {x - r} {y}Q{x} {y} {x} {y - r}Z")


def render(palette: Palette, fire: Fire) -> str:
    colour = accent(palette, fire)
    dot = 46 * math.cos(math.pi / 4)        # on the outer ring, up and to the right
    sparkles = "".join(f'<path d="{_sparkle(*s)}" fill="{palette.sky}"/>' for s in SPARKLES)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="{NAME}"><title>{NAME}</title>'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{palette.top}"/><stop offset="1" stop-color="{palette.bottom}"/>'
        '</linearGradient></defs>'
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="14" fill="url(#bg)" '
        f'stroke="{palette.border}" stroke-width="1"/>'
        + _ring(46, palette.ring)
        + _line(_ticks(), palette.ring, 1.2)
        + _ring(31, palette.ring, ' stroke-dasharray="3 4"')
        + f'<circle cx="{CX + dot:.2f}" cy="{CY - dot:.2f}" r="4" fill="{colour}"/>'
        + _line(FLAME, palette.text, 1.4)
        + f'<path d="{FLAME_CORE}" fill="{colour}"/>'
        + _line(BOWL, palette.text, 1.4)
        + _line(LEGS, palette.text, 1.4)
        + f'<text x="140" y="78" fill="{palette.text}" font-family="{FONT}" font-size="44">{NAME}</text>'
        + _line(MOON, palette.sky, 1.4)
        + sparkles
        + "</svg>\n"
    )


def build(root: Path, fire: Fire) -> list[Path]:
    """Write header-dark.svg and header-light.svg into root/assets/header."""
    out = root / "assets" / "header"
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for palette in PALETTES:
        path = out / f"header-{palette.name}.svg"
        path.write_text(render(palette, fire), encoding="utf-8", newline="\n")
        paths.append(path)
    return paths


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Draw the name banner.")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="the profile folder")
    args = parser.parse_args(argv)
    state_file = args.root / "assets" / "hearth-state.json"
    state = (json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists()
             else {"version": VERSION, "offerings": []})
    fire = fire_from(parse_state(state), datetime.now(timezone.utc))
    for path in build(args.root, fire):
        print(f"wrote {path} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
