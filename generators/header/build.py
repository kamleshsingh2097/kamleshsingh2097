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
# the rotating line under the name, and each phrase's (values, keyTimes) over one loop
PHRASES = (
    "Software Engineering Intern",
    "FastAPI · Python · RAG",
    "Docker · Kubernetes · Cloud",
    "Shipping intelligence, one pipeline at a time.",
)
FADES = (
    ("1;1;0;0;1", "0;0.19;0.22;0.97;1"),
    ("0;0;1;1;0;0", "0;0.22;0.25;0.44;0.47;1"),
    ("0;0;1;1;0;0", "0;0.47;0.50;0.69;0.72;1"),
    ("0;0;1;1;0;0", "0;0.72;0.75;0.94;0.97;1"),
)
LOOP = 16                       # seconds
FONT = "Georgia, 'Times New Roman', serif"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
CX, CY = 72, 64                 # centre of the dial
TICKS = 16
TEXT_X = 136                    # left edge of the name and rotating line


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
    muted: str                  # rotating line, and smoke over a burning fire
    smoke: str                  # smoke over a doused fire
    glow: float                 # strength of the halo behind the flame


DARK = Palette("dark", top="#121622", bottom="#182334", text="#F1E9DA", ring="#8C9AB5",
               border="#2A3448", sky="#F1E9DA", doused="#8FA6C0", cold="#737B8C",
               muted="#A9B4C8", smoke="#B8C4D9", glow=0.6)
LIGHT = Palette("light", top="#F6F3EE", bottom="#ECE5DA", text="#26262F", ring="#857A69",
                border="#D5CCBD", sky="#6F6557", doused="#4F6680", cold="#6E6A66",
                muted="#5F584D", smoke="#525B6B", glow=0.3)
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

FLAME = ("M72 35C76 45 87 50 87 60C87 66 80 69 72 69C64 69 57 66 57 60"
         "C57 53 62 49 63 43C67 47 69 46 72 35Z")
FLAME_CORE = "M72 49C74 55 80 57 80 62.5C80 66 76.5 68 72 68C67.5 68 64 66 64 62.5C64 57 70 55 72 49Z"
BOWL = "M52 71H92L85 80H59Z"
LEGS = "M61 80L57 88M72 80V87M83 80L87 88"
SMOKE = ("M68 36C62 30 73 25 67 17", "M77 39C83 33 73 27 79 20")
# x, drift, seconds per rise, start offset
EMBERS = ((65, -6, 3.1, -0.4), (70, 3, 3.9, -1.7), (76, -3, 4.3, -2.9), (80, 6, 3.5, -2.2))
MOON = "M798 41A16 16 0 1 0 808 66A15 15 0 0 1 798 41Z"
SPARKLES = ((752, 40, 5), (826, 88, 4), (724, 82, 3))     # x, y, radius
MICRO_STARS = ((640, 36, 2.5), (690, 26, 2), (710, 58, 1.8))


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
            f'stroke-width="1.4"{extra}/>')


def _ticks() -> str:
    """Short radial marks, like a ring of standing stones seen from above."""
    marks = []
    for i in range(TICKS):
        x, y = math.cos(math.tau * i / TICKS), math.sin(math.tau * i / TICKS)
        marks.append(f"M{CX + 37 * x:.2f} {CY + 37 * y:.2f}L{CX + 42 * x:.2f} {CY + 42 * y:.2f}")
    return "".join(marks)


def _sparkle(x: int, y: int, r: float) -> str:
    return (f"M{x} {y - r}Q{x} {y} {x + r} {y}Q{x} {y} {x} {y + r}"
            f"Q{x} {y} {x - r} {y}Q{x} {y} {x} {y - r}Z")


def _animate(attribute: str, values: str, seconds: float, begin: float = 0) -> str:
    return (f'<animate attributeName="{attribute}" values="{values}" dur="{seconds}s" '
            f'begin="{begin}s" repeatCount="indefinite"/>')


def _move(kind: str, values: str, seconds: float, begin: float = 0) -> str:
    return (f'<animateTransform attributeName="transform" type="{kind}" values="{values}" '
            f'dur="{seconds}s" begin="{begin}s" repeatCount="indefinite"/>')


def _halo(burning: bool) -> str:
    """Soft light behind the flame; it breathes only while the fire burns."""
    circle = f'<circle cx="{CX}" cy="58" r="36" fill="url(#glow)"'
    if not burning:
        return circle + ' opacity="0.5"/>'
    return (circle + ">" + _animate("opacity", "0.75;1;0.8;0.95;0.75", 4.6)
            + _animate("r", "34;38;35;37;34", 4.6) + "</circle>")


def _core(colour: str, burning: bool) -> str:
    """The inner flame, which stretches from its base while the fire burns."""
    path = f'<path d="{FLAME_CORE}" fill="{colour}"/>'
    if not burning:
        return path
    flicker = _move("scale", "1 1;0.93 1.1;1.05 0.95;0.97 1.06;1 1", 2.8)
    return (f'<g transform="translate({CX} 68)"><g>{flicker}'
            f'<g transform="translate({-CX} -68)">{path}</g></g></g>')


def _smoke(palette: Palette, doused: bool) -> str:
    """Two wisps half a loop apart. A doused fire's are heavier and travel further."""
    colour, width, peak, drift = ((palette.smoke, 2.2, 0.7, "0 7;0 -12") if doused
                                  else (palette.muted, 1.3, 0.5, "0 5;0 -8"))
    wisps = []
    for d, begin in zip(SMOKE, (0, -3)):
        wisps.append(f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" '
                     f'stroke-linecap="round" opacity="0">'
                     + _animate("opacity", f"0;{peak};0", 6, begin)
                     + _move("translate", drift, 6, begin) + "</path>")
    return "".join(wisps)


def _embers(colour: str) -> str:
    sparks = []
    for x, drift, seconds, begin in EMBERS:
        sparks.append(f'<circle cx="{x}" cy="46" r="1.6" fill="{colour}" opacity="0">'
                      + _animate("cy", "46;12", seconds, begin)
                      + _animate("cx", f"{x};{x + drift}", seconds, begin)
                      + _animate("opacity", "0;1;0", seconds, begin) + "</circle>")
    return "".join(sparks)


def _orbit_dot(colour: str) -> str:
    offset = 46 * math.cos(math.pi / 4)     # on the outer ring, up and to the right
    at = f'cx="{CX + offset:.2f}" cy="{CY - offset:.2f}"'
    return (f'<circle {at} r="7" fill="{colour}" opacity="0.3">'
            + _animate("r", "5;9;5", 3.6) + _animate("opacity", "0.4;0.08;0.4", 3.6)
            + f'</circle><circle {at} r="4" fill="{colour}"/>')


def _phrases(colour: str) -> str:
    """Stacked lines that take turns. Only the first shows where animation does not run."""
    lines = []
    for i, (phrase, (values, times)) in enumerate(zip(PHRASES, FADES)):
        lines.append(f'<text x="{TEXT_X + 1}" y="105" fill="{colour}" font-family="{SANS}" '
                     f'font-size="18" letter-spacing="0.5" opacity="{int(i == 0)}">{phrase}'
                     f'<animate attributeName="opacity" values="{values}" keyTimes="{times}" '
                     f'dur="{LOOP}s" repeatCount="indefinite"/></text>')
    return "".join(lines)


def render(palette: Palette, fire: Fire) -> str:
    colour = accent(palette, fire)
    burning = fire.status == "burning"
    sparkles = "".join(f'<path d="{_sparkle(*s)}" fill="{palette.sky}"/>' for s in SPARKLES)
    stars = "".join(f'<path d="{_sparkle(*s)}" fill="{palette.sky}" opacity="0.6"/>'
                    for s in MICRO_STARS)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="{NAME}"><title>{NAME}</title>'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{palette.top}"/><stop offset="1" stop-color="{palette.bottom}"/>'
        '</linearGradient><radialGradient id="glow">'
        f'<stop offset="0" stop-color="{colour}" stop-opacity="{palette.glow}"/>'
        f'<stop offset="1" stop-color="{colour}" stop-opacity="0"/>'
        '</radialGradient></defs>'
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="14" fill="url(#bg)" '
        f'stroke="{palette.border}" stroke-width="1"/>'
        + _halo(burning)
        + _ring(46, palette.ring)
        + _line(_ticks(), palette.ring, 1.8)
        + _ring(33, palette.ring, ' stroke-dasharray="3 4"')
        + _orbit_dot(colour)
        + _line(FLAME, palette.text, 1.6)
        + _core(colour, burning)
        + _line(BOWL, palette.text, 1.6)
        + _line(LEGS, palette.text, 1.6)
        + (_smoke(palette, fire.status == "doused") if fire.status != "cold" else "")
        + (_embers(colour) if burning else "")
        + f'<text x="{TEXT_X}" y="64" fill="{palette.text}" font-family="{FONT}" '
        f'font-size="44">{NAME}</text>'
        f'<rect x="{TEXT_X + 1}" y="80" width="56" height="2" rx="1" fill="{colour}"/>'
        + _phrases(palette.muted)
        + _line(MOON, palette.sky, 1.8)
        + sparkles
        + stars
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
