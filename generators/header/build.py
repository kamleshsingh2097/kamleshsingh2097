"""Draw the name banner (dark + light SVG) in the colour of the hearth's main flame.

    python -m generators.header.build

A clock-face hearth dial on the left, the name beside it, a cropped astrolabe on the right.
The flame and the dials' accents take the colour of the fire in assets/hearth-state.json.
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

W, H = 880, 176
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
CX, CY = 88, 88                 # centre of the hearth dial
AX = 836                        # centre x of the astrolabe, cropped by the right edge
TEXT_X = 192                    # left edge of the name
NUMERALS = ("XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI")


@dataclass(frozen=True)
class Palette:
    name: str
    top: str                    # gradient, top left
    bottom: str                 # gradient, bottom right
    text: str
    ring: str                   # dial lines
    border: str
    doused: str                 # accent when spring water has put the fire out
    cold: str                   # accent when nothing is in the hearth
    muted: str                  # rotating line, and smoke over a burning fire
    smoke: str                  # smoke over a doused fire
    glow: float                 # strength of the halo behind the flame


DARK = Palette("dark", top="#121622", bottom="#182334", text="#F1E9DA", ring="#8C9AB5",
               border="#2A3448", doused="#8FA6C0", cold="#737B8C",
               muted="#A9B4C8", smoke="#B8C4D9", glow=0.55)
LIGHT = Palette("light", top="#F6F3EE", bottom="#ECE5DA", text="#26262F", ring="#857A69",
                border="#D5CCBD", doused="#4F6680", cold="#6E6A66",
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

# the flame's resting shape, then the shapes it flickers through
FLAME_FRAMES = (
    "M88 56C90 68 105 74 105 90C105 101 98 108 88 108C78 108 71 101 71 91C71 83 76 79 78 71C81 76 83 78 84 79C82 70 84 63 88 56Z",
    "M92 57C89 69 104 76 105 91C106 101 98 108 88 108C78 108 70 101 71 90C72 82 77 77 75 68C80 73 83 76 85 77C84 68 88 62 92 57Z",
    "M84 56C88 68 106 73 105 89C105 101 98 108 88 108C78 108 71 101 71 92C71 84 77 81 80 73C82 77 83 79 85 80C80 71 80 63 84 56Z",
)
CORE_FRAMES = (
    "M88 76C90 85 98 88 98 97C98 103 94 107 88 107C82 107 78 103 78 98C78 90 86 87 88 76Z",
    "M85 77C89 85 97 90 97 98C97 104 93 107 88 107C82 107 78 103 78 97C78 90 85 87 85 77Z",
    "M91 76C90 85 99 89 98 97C97 103 94 107 88 107C82 107 79 103 79 98C79 91 89 86 91 76Z",
)
FLAME, FLAME_CORE = FLAME_FRAMES[0], CORE_FRAMES[0]
BOWL = "M70 111Q88 117 106 111"
SMOKE = ("M84 52C78 46 89 41 83 33", "M93 55C99 49 89 43 95 35")
# x, drift, seconds per rise, start offset
EMBERS = ((80, -5, 3.1, -0.4), (92, 5, 3.9, -1.7), (97, 3, 3.5, -2.2))
# x, y, radius, seconds per twinkle
SPARKLES = ((560, 34, 5, 4.5), (622, 62, 3, 3.5), (668, 28, 3.5, 3.75),
            (596, 140, 3, 3.5), (690, 148, 4.5, 4.25), (520, 58, 2.5, 3.25))
# threads running to the astrolabe: path, line opacity, seconds for the dot to travel
THREADS = (("M150 48C300 22 520 70 732 79", 0.3, 11),
           ("M150 130C300 158 520 112 732 100", 0.3, 15),
           ("M150 135C300 166 520 134 732 111", 0.18, 19))
# the reference design's own violet tints; other accents are lightened to match
REFERENCE_TINTS = {"#B999F2": ("#DCC8FF", "#FFF8EC"), "#6A4BB3": ("#A98CE6", "#F3ECFF")}


def accent(palette: Palette, fire: Fire) -> str:
    """The colour of the main flame, or a muted tone when nothing burns."""
    if fire.status == "burning":
        return ACCENTS[palette.name][fire.flames[0]]
    return palette.doused if fire.status == "doused" else palette.cold


def _line(d: str, colour: str, width: float, opacity: float = 1) -> str:
    return (f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" '
            f'opacity="{opacity}" stroke-linecap="round"/>')


def _ring(cx: int, r: float, colour: str, width: float, opacity: float = 1,
          extra: str = "") -> str:
    return (f'<circle cx="{cx}" cy="{CY}" r="{r}" fill="none" stroke="{colour}" '
            f'stroke-width="{width}" opacity="{opacity}"{extra}/>')


def _spin(content: str, cx: int, seconds: int, reverse: bool = False) -> str:
    start, end = (360, 0) if reverse else (0, 360)
    return (f'<g>{content}<animateTransform attributeName="transform" type="rotate" '
            f'from="{start} {cx} {CY}" to="{end} {cx} {CY}" dur="{seconds}s" '
            'repeatCount="indefinite"/></g>')


def _ticks(cx: int, inner: int, outer: int, count: int, skip: int = 0) -> str:
    """Radial marks clockwise from 12 o'clock, leaving out every skip-th one."""
    marks = []
    for i in range(count):
        if skip and i % skip == 0:
            continue
        x, y = math.sin(math.tau * i / count), -math.cos(math.tau * i / count)
        marks.append(f"M{cx + inner * x:.2f} {CY + inner * y:.2f}"
                     f"L{cx + outer * x:.2f} {CY + outer * y:.2f}")
    return "".join(marks)


def _mix(colour: str, amount: float) -> str:
    """Lighten a hex colour towards white."""
    channels = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(c + (255 - c) * amount):02X}" for c in channels)


def _tints(palette: Palette, colour: str) -> tuple[str, str]:
    """The base of the flame body and the fill of its heart."""
    if colour in REFERENCE_TINTS:
        return REFERENCE_TINTS[colour]
    heart = "#FFF8EC" if palette.name == "dark" else _mix(colour, 0.9)
    return _mix(colour, 0.45), heart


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
    circle = f'<circle cx="{CX}" cy="{CY}" r="56" fill="url(#glow)"'
    if not burning:
        return circle + ' opacity="0.5"/>'
    return circle + ">" + _animate("opacity", "0.7;1;0.8;0.95;0.7", 4.6) + "</circle>"


def _flame(frames: tuple[str, ...], fill: str, seconds: float, burning: bool) -> str:
    """One layer of the flame, which changes shape only while the fire burns."""
    path = f'<path d="{frames[0]}" fill="{fill}"'
    if not burning:
        return path + "/>"
    return path + ">" + _animate("d", ";".join((*frames, frames[0])), seconds) + "</path>"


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
        sparks.append(f'<circle cx="{x}" cy="66" r="1.3" fill="{colour}" opacity="0">'
                      + _animate("cy", "66;46", seconds, begin)
                      + _animate("cx", f"{x};{x + drift}", seconds, begin)
                      + _animate("opacity", "0;1;0", seconds, begin) + "</circle>")
    return "".join(sparks)


def _astrolabe(palette: Palette, colour: str) -> str:
    """Threads, twinkling stars and the layered dial cropped by the right edge."""
    ring = palette.ring
    threads = "".join(
        _line(d, ring, 0.8, opacity)
        + f'<circle r="2" fill="{colour}" opacity="0.8">'
        + f'<animateMotion path="{d}" dur="{seconds}s" repeatCount="indefinite"/></circle>'
        for d, opacity, seconds in THREADS)
    stars = "".join(
        f'<path d="{_sparkle(x, y, r)}" fill="{ring}">'
        + _animate("opacity", "0.25;0.9;0.25", seconds) + "</path>"
        for x, y, r, seconds in SPARKLES)
    return (
        threads + stars
        + _ring(AX, 132, ring, 0.8, 0.35) + _ring(AX, 112, ring, 1, 0.5)
        + _spin(_line(_ticks(AX, 103, 111, 90), ring, 0.9, 0.5), AX, 180)
        + _spin(_ring(AX, 90, ring, 5, 0.22, ' stroke-dasharray="3 4.07"'), AX, 90, True)
        + _ring(AX, 72, ring, 0.8, 0.45)
        + _spin(_ring(AX, 56, colour, 1.5, 0.7, ' stroke-dasharray="60 28"')
                + f'<circle cx="{AX}" cy="16" r="3.5" fill="{colour}"/>', AX, 40)
        + _spin(_line(_ticks(AX, 22, 44, 12), ring, 0.8, 0.4), AX, 60, True)
        + _ring(AX, 14, ring, 1, 0.6)
        + f'<circle cx="{AX}" cy="{CY}" r="3" fill="{colour}"/>'
    )


def _numerals(colour: str) -> str:
    marks = []
    for i, numeral in enumerate(NUMERALS):
        x = CX + 59 * math.sin(math.tau * i / 12)
        y = CY - 59 * math.cos(math.tau * i / 12) + 2.6
        marks.append(f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="middle" '
                     f'font-family="Georgia,serif" font-size="7.5" fill="{colour}">{numeral}</text>')
    return "".join(marks)


def _hearth_dial(palette: Palette, colour: str) -> str:
    """The clock face around the flame. Its dot circles the rim in every state."""
    ring = palette.ring
    studs = "".join(
        f'<circle cx="{x}" cy="{y}" r="2.2" fill="{palette.top}" stroke="{ring}"/>'
        for x, y in ((124.77, 51.23), (124.77, 124.77), (51.23, 124.77), (51.23, 51.23)))
    rim_dot = (f'<circle cx="{CX}" cy="11" r="3.5" fill="{colour}"/>'
               f'<circle cx="{CX}" cy="11" r="6.5" fill="none" stroke="{colour}" '
               'stroke-width="1" opacity="0.5"/>')
    return (
        _ring(CX, 77, ring, 1.4) + _ring(CX, 74, ring, 0.6, 0.6)
        + _spin(_line(_ticks(CX, 69, 73, 72, 6), ring, 0.8, 0.8)
                + _line(_ticks(CX, 66, 73, 12), ring, 1.8), CX, 120)
        + _numerals(ring)
        + _ring(CX, 52, ring, 1, 0.9)
        + _spin(_ring(CX, 47, ring, 4, 0.55, ' stroke-dasharray="2.46 2.46"')
                + _ring(CX, 44.5, ring, 0.8), CX, 48, True)
        + _spin(_ring(CX, 40, colour, 2, 1,
                      ' stroke-dasharray="42 20 8 20" stroke-linecap="round"'), CX, 30)
        + _ring(CX, 36, ring, 0.7, 0.8, ' stroke-dasharray="1 3"')
        + studs
        + _spin(rim_dot, CX, 12)
        + _spin(f'<path d="M88 33L90.5 38.5L88 44L85.5 38.5Z" fill="{colour}"/>', CX, 8)
    )


def _phrases(colour: str) -> str:
    """Stacked lines that take turns. Only the first shows where animation does not run."""
    lines = []
    for i, (phrase, (values, times)) in enumerate(zip(PHRASES, FADES)):
        lines.append(f'<text x="{TEXT_X + 1}" y="130" fill="{colour}" font-family="{SANS}" '
                     f'font-size="18" letter-spacing="0.5" opacity="{int(i == 0)}">{phrase}'
                     f'<animate attributeName="opacity" values="{values}" keyTimes="{times}" '
                     f'dur="{LOOP}s" repeatCount="indefinite"/></text>')
    return "".join(lines)


def render(palette: Palette, fire: Fire) -> str:
    colour = accent(palette, fire)
    burning = fire.status == "burning"
    lift, heart = _tints(palette, colour)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="{NAME}"><title>{NAME}</title>'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{palette.top}"/><stop offset="1" stop-color="{palette.bottom}"/>'
        '</linearGradient><radialGradient id="glow">'
        f'<stop offset="0" stop-color="{colour}" stop-opacity="{palette.glow}"/>'
        f'<stop offset="1" stop-color="{colour}" stop-opacity="0"/>'
        '</radialGradient><linearGradient id="fire" x1="0" y1="1" x2="0" y2="0">'
        f'<stop offset="0" stop-color="{lift}"/><stop offset="0.6" stop-color="{colour}"/>'
        '</linearGradient><clipPath id="card">'
        f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="13" fill="{palette.top}"/>'
        '</clipPath></defs>'
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="14" fill="url(#bg)" '
        f'stroke="{palette.border}" stroke-width="1"/>'
        + f'<g clip-path="url(#card)">{_astrolabe(palette, colour)}</g>'
        + _halo(burning)
        + _hearth_dial(palette, colour)
        + '<g transform="translate(88 90) scale(1.16) translate(-88 -90)">'
        + _flame(FLAME_FRAMES, "url(#fire)", 2.2, burning)
        + _flame(CORE_FRAMES, heart, 1.5, burning)
        + "</g>"
        + _line(BOWL, palette.ring, 1.8)
        + (_smoke(palette, fire.status == "doused") if fire.status != "cold" else "")
        + (_embers(colour) if burning else "")
        + f'<text x="{TEXT_X}" y="86" fill="{palette.text}" font-family="{FONT}" '
        f'font-size="44">{NAME}</text>'
        f'<rect x="{TEXT_X + 1}" y="103" width="56" height="2" rx="1" fill="{colour}"/>'
        + _phrases(palette.muted)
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
