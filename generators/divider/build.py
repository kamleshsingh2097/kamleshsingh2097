"""Draw the clockwork section dividers (dark + light SVG, 3 moon phases) in the hearth's flame colour.

    python -m generators.divider.build

The gears turn in every state; sparks run along the rails only while the fire burns.
The accent colours are the banner's (see generators/header/build.py).
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from ..brazier.rules import VERSION, Fire, fire_from, parse_state
from ..header.build import PALETTES, Palette, _mix, accent

REPO_ROOT = Path(__file__).resolve().parents[2]

W, H = 900, 84
PHASES = (1, 2, 3)
# the metal of each theme, which the fire does not change: (bright, dim)
METALS = {"dark": ("#A9B0C2", "#66718C"), "light": ("#3B3644", "#857A69")}
# the reference design's own violet highlights; other accents are lightened to match
HIGHLIGHTS = {"#B999F2": "#D3C2F5", "#6A4BB3": "#9474D6"}

RAIL = "M78-7H104L114-3H330L338 0L330 3H114L104 7H78Z"
DIAMOND = "M130-7L137 0L130 7L123 0Z"       # one on each side of the gears
FLAME_RIGHT = "M0-11L7 7H0Z"
FLAME_LEFT = "M0-11L-7 7H0Z"

# Moon-phase lit paths centred at (0, 0), radius 5.5
MOON_PATHS = {
    1: "M0-5.5A5.5 5.5 0 0 1 0 5.5A2.8 5.5 0 0 0 0-5.5Z",   # waxing crescent
    2: "M0-4.2A4.2 4.2 0 1 1 0 4.2A4.2 4.2 0 1 1 0-4.2Z",   # full moon
    3: "M0-5.5A5.5 5.5 0 0 0 0 5.5A2.8 5.5 0 0 1 0-5.5Z",   # waning crescent
}
NEEDLE_BEGIN = {1: "0s", 2: "-6.7s", 3: "-13.3s"}


def _gear_outline(teeth: int, root: float, tip: float, first: float) -> str:
    """A cog's outline. `first` is the angle in degrees of the first tooth's centre."""
    pitch = 360 / teeth
    points = []
    for i in range(teeth):
        for radius, offset in ((root, -0.3), (tip, -0.16), (tip, 0.16), (root, 0.3)):
            angle = math.radians(first + (i + offset) * pitch)
            points.append(f"{radius * math.cos(angle):.2f} {radius * math.sin(angle):.2f}")
    return "M" + "L".join(points) + "Z"


SMALL_GEAR = _gear_outline(10, 8, 11.7, 0)
MEDIUM_GEAR = _gear_outline(14, 12, 15.7, -90)
BIG_GEAR = _gear_outline(28, 26, 29.7, -90)


def _path(d: str, fill: str = "none", stroke: str = "none", extra: str = "") -> str:
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}"{extra}/>'


def _circle(r: float, fill: str = "none", stroke: str = "none", extra: str = "") -> str:
    return f'<circle r="{r}" fill="{fill}" stroke="{stroke}"{extra}/>'


def _spin(content: str, start: int, end: int, seconds: float) -> str:
    return (f'<g>{content}<animateTransform attributeName="transform" type="rotate" '
            f'from="{start}" to="{end}" dur="{seconds}s" repeatCount="indefinite"/></g>')


def _spokes(count: int, inner: float, outer: float, stroke: str) -> str:
    spokes = []
    for i in range(count):
        angle = math.radians(-90 + i * 360 / count)
        x, y = math.cos(angle), math.sin(angle)
        d = f"M{inner * x:.2f} {inner * y:.2f}L{outer * x:.2f} {outer * y:.2f}"
        spokes.append(_path(d, stroke=stroke, extra=' stroke-width="1.8"'))
    return "".join(spokes)


def _cog(x: int, outline: str, hub: float, spokes: int, stroke: str, fill: str,
         end: int, seconds: float) -> str:
    """A turning gear centred at (x, 0); the big one has no spokes."""
    parts = _path(outline, fill, stroke, ' fill-opacity="0.14"') + _circle(hub, stroke=stroke)
    if spokes:
        parts += _spokes(spokes, 3, hub, stroke) + _circle(3, stroke=stroke)
    return f'<g transform="translate({x} 0)">{_spin(parts, 0, end, seconds)}</g>'


def _side(mirror: int, colour: str, highlight: str, metal: str, dim: str, burning: bool) -> str:
    """One arm of the divider; mirror is 1 for the right and -1 for the left."""
    parts = [_path(RAIL, stroke=metal),
             _path("M116 0H326", stroke=dim, extra=' stroke-width="0.8"')]
    parts += [_circle(1.8, metal, extra=f' cx="{x}"') for x in (86, 98, 160, 220, 280)]
    parts.append(_path(DIAMOND, colour, metal))
    parts.append(_path("M338-1.2L434 0L338 1.2Z", metal))
    if burning:
        parts.append(f'<circle cy="0" r="2.2" fill="{highlight}" stroke="none" opacity="0">'
                     '<animate attributeName="cx" values="326;118" dur="5s" '
                     'repeatCount="indefinite"/>'
                     '<animate attributeName="opacity" values="0;1;1;0" dur="5s" '
                     'repeatCount="indefinite"/></circle>')
    return f'<g transform="scale({mirror} 1)">{"".join(parts)}</g>'


def _moons(phase: int, colour: str, metal: str) -> str:
    """A pair of moon-phase medallions at x = ±190, oriented identically."""
    lit = MOON_PATHS[phase]
    medallion = _circle(5.5, stroke=metal, extra=' stroke-width="1"') + _path(lit, colour)
    return (
        f'<g transform="translate(-190 0)">{medallion}</g>'
        f'<g transform="translate(190 0)">{medallion}</g>'
    )


def render(palette: Palette, fire: Fire, phase: int = 1) -> str:
    if phase not in MOON_PATHS:
        raise ValueError(f"Unknown divider phase: {phase!r}")
    colour = accent(palette, fire)
    highlight = HIGHLIGHTS.get(colour) or _mix(colour, 0.4)
    metal, dim = METALS[palette.name]
    burning = fire.status == "burning"
    needle = ('<g>' + _path("M-2.5 6L0-14L2.5 6Z", dim, extra=' opacity="0.6"')
              + '<animateTransform attributeName="transform" type="rotate" '
              f'values="-70 0 6;70 0 6;-70 0 6" dur="20s" begin="{NEEDLE_BEGIN[phase]}" '
              'repeatCount="indefinite"/></g>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="Clockwork divider (phase {phase})">'
        f'<g transform="translate({W // 2} {H // 2})" stroke-width="1.2" stroke-linejoin="round">'
        + _side(1, colour, highlight, metal, dim, burning)
        + _side(-1, colour, highlight, metal, dim, burning)
        + _moons(phase, colour, metal)
        + _cog(-66, SMALL_GEAR, 5.5, 4, dim, dim, 360, 12)
        + _cog(66, SMALL_GEAR, 5.5, 4, dim, dim, 360, 12)
        + _cog(-42, MEDIUM_GEAR, 9.5, 6, metal, dim, -360, 16.8)
        + _cog(42, MEDIUM_GEAR, 9.5, 6, metal, dim, -360, 16.8)
        + _cog(0, BIG_GEAR, 23.5, 0, metal, colour, 360, 33.6)
        + _spin(_circle(20, stroke=colour,
                        extra=' stroke-width="2.4" stroke-dasharray="22 9.42"'), 0, -360, 20)
        + _circle(16, stroke=dim)
        + _path("M-6-32L0-42L6-32ZM-6 32L0 42L6 32Z", metal)
        + needle
        + _path(FLAME_RIGHT, colour)
        + _path(FLAME_LEFT, highlight)
        + _path("M-10 7H10", stroke=metal, extra=' stroke-width="1.6"')
        + "</g></svg>\n"
    )


def build(root: Path, fire: Fire) -> list[Path]:
    """Write divider-{1,2,3}-{dark,light}.svg into root/assets/divider."""
    out = root / "assets" / "divider"
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for phase in PHASES:
        for palette in PALETTES:
            path = out / f"divider-{phase}-{palette.name}.svg"
            path.write_text(render(palette, fire, phase=phase), encoding="utf-8", newline="\n")
            paths.append(path)
    return paths


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Draw the section dividers.")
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
