"""Render a commit-history tree with one limb per active season-year.

Adapted from Marie-Lynne Block's profile generator
(https://github.com/MarieLynneBlock/MarieLynneBlock, generators/garden/tree.py), whose README
invites forking it. See NOTICE.md. What is hers: the limb, trunk, twig-fan and foliage drawing.
What was changed here:

  * history uses this repo's format ({"public": n, "private": n} per season)
  * private contributions are drawn as twinkling mint four-point stars around the season's twigs;
    seasons with only private activity grow bare twigs, and a limb's size counts private work
    at a quarter of its weight so a pile of tiny private commits barely changes the shape
  * framed in a Meridian Astrolabe plate matching the profile's header and dividers
"""

from __future__ import annotations

import math
import random
from datetime import date

from ..theme import Theme, esc
from . import lsystem
from .history import SEASONS as HISTORY_SEASONS
from .history import summary as history_summary

PRIVATE_WEIGHT = 0.25    # how much private activity counts towards a limb's size
DY = 44
SERIF = "Georgia, 'Times New Roman', serif"

Point = tuple[float, float]
Palette = tuple[list[str], list[str]]

TOKENS = {
    "dark": {
        "plate_a": "#121622",
        "plate_b": "#182334",
        "border": "#2A3448",
        "line": "#8C9AB5",
        "metal": "#A9B0C2",
        "mint": "#4FE3A8",
        "title": "#F1E9DA",
        "sub": "#A9B4C8",
        "bark0": "#66718C",
        "bark1": "#A9B0C2",
        "wood": "#8C9AB5",
    },
    "light": {
        "plate_a": "#F6F3EE",
        "plate_b": "#ECE5DA",
        "border": "#D5CCBD",
        "line": "#857A69",
        "metal": "#3B3644",
        "mint": "#127A54",
        "title": "#26262F",
        "sub": "#5F584D",
        "bark0": "#3B3644",
        "bark1": "#857A69",
        "wood": "#5F584D",
    },
}

LEAVES = {
    "dark": {
        "winter": ["#A9B4C8", "#8C9AB5", "#C8D0DE"],
        "spring": ["#D9A7B8", "#C48FA6", "#E8C3CF"],
        "summer": ["#9FC48A", "#85AD77", "#BAD6A6"],
        "autumn": ["#E0A468", "#C9844F", "#EBC083"],
    },
    "light": {
        "winter": ["#4F6688", "#62789A", "#3D5170"],
        "spring": ["#9A4F6E", "#AD6683", "#7F3D59"],
        "summer": ["#4C6B36", "#5F7F47", "#3B552A"],
        "autumn": ["#9A5324", "#AD6A33", "#7E401A"],
    },
}

MOONS = (
    (204.8, 176.1, "M204.8 172.1a4 4 0 0 1 0 8a2 4 0 0 0 0-8"),
    (262.9, 130.6, "M262.9 126.6a4 4 0 0 1 0 8a2 4 0 0 1 0-8"),
    (450.0, 77.0, "M450 73a4 4 0 0 1 0 8a4 4 0 0 1 0-8"),
    (637.1, 130.6, "M637.1 126.6a4 4 0 0 0 0 8a2 4 0 0 1 0-8"),
    (695.2, 176.1, "M695.2 172.1a4 4 0 0 0 0 8a2 4 0 0 0 0-8"),
)

BG_STARS = (
    (668, 62, 3.5),
    (742, 128, 5.0),
    (812, 74, 3.0),
    (790, 250, 3.5),
    (846, 188, 2.5),
    (706, 330, 3.0),
    (150, 130, 3.0),
    (208, 92, 2.5),
)

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _text(
    x: float, y: float, content: str, fill: str, size: int = 12,
    anchor: str = "start", weight: str = "normal",
) -> str:
    attrs = [
        f'x="{x:.1f}"',
        f'y="{y:.1f}"',
        f'fill="{fill}"',
        f'font-family="{SERIF}"',
        f'font-size="{size}"',
    ]
    if anchor != "start":
        attrs.append(f'text-anchor="{anchor}"')
    if weight != "normal":
        attrs.append(f'font-weight="{weight}"')
    return f'<text {" ".join(attrs)}>{esc(content)}</text>'


def _star_d(x: float, y: float, s: float) -> str:
    return (
        f"M{x:.1f} {y - s:.1f}"
        f"q0 {s:.1f} {s:.1f} {s:.1f}"
        f"q-{s:.1f} 0 -{s:.1f} {s:.1f}"
        f"q0 -{s:.1f} -{s:.1f} -{s:.1f}"
        f"q{s:.1f} 0 {s:.1f} -{s:.1f}z"
    )


def _degree_ticks() -> str:
    cmds = []
    for deg in range(-75, 76, 3):
        rad = math.radians(deg)
        r_in = 332 if deg % 15 == 0 else 336
        x1, y1 = 450 + 340 * math.sin(rad), 430 - 340 * math.cos(rad)
        x2, y2 = 450 + r_in * math.sin(rad), 430 - r_in * math.cos(rad)
        cmds.append(f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}")
    return "".join(cmds)


def _ratio(value: float, maximum: float) -> float:
    if maximum <= 0 or value <= 0:
        return 0.0
    return math.log1p(value) / math.log1p(maximum)


def _fireflies(points: list[Point], count: int, theme: Theme, rng: random.Random,
               bounds: tuple[float, float, float, float]) -> str:
    """Twinkling mint stars scattered around a season's twig tips (reduced-motion aware)."""
    left, top, right, bottom = bounds
    cx = sum(x for x, _ in points) / len(points)
    cy = sum(y for _, y in points) / len(points)
    spread = math.sqrt(sum((x - cx) ** 2 + (y - cy) ** 2 for x, y in points) / len(points))
    radius = min(44, 12 + .6 * spread)
    mint = TOKENS[theme.name]["mint"]
    stars = []
    for _ in range(count):
        for _attempt in range(8):       # re-roll instead of clamping, which would pile stars on an edge
            angle, dist = rng.uniform(0, math.tau), radius * math.sqrt(rng.random())
            x, y = cx + math.cos(angle) * dist, cy + math.sin(angle) * dist - 4
            if left <= x <= right and top <= y <= bottom:
                break
        else:
            continue
        size = rng.uniform(1.3, 2.3)
        delay = rng.uniform(0, 4)
        duration = rng.uniform(2.6, 4.6)
        rx, ry, rs = round(x, 1), round(y, 1), round(1.7 * size + 0.6, 1)
        stars.append(
            f'<path class="ff" style="animation-delay:-{delay:.1f}s;'
            f'animation-duration:{duration:.1f}s" d="{_star_d(rx, ry, rs)}"/>'
        )
    return f'<g class="private" fill="{mint}">' + "".join(stars) + "</g>"


def _bezier(p0: Point, p1: Point, p2: Point, p3: Point, t: float) -> Point:
    u = 1 - t
    return (
        u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
        u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1],
    )


def _ribbon(points: list[Point], widths: list[float], fill: str) -> str:
    left, right = [], []
    for index, (x, y) in enumerate(points):
        a = points[max(index - 1, 0)]
        b = points[min(index + 1, len(points) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        norm = math.hypot(dx, dy) or 1
        nx, ny = -dy / norm * widths[index] / 2, dx / norm * widths[index] / 2
        left.append(f"{x + nx:.1f} {y + ny:.1f}")
        right.append(f"{x - nx:.1f} {y - ny:.1f}")
    return f'<path d="M{"L".join(left)}L{"L".join(reversed(right))}Z" fill="{fill}"/>'


# Per season: share of tips in leaf, leaves per tip, leaf size.
FOLIAGE = {
    "winter": (.55, 1, .8),
    "spring": (1.0, 2, 1.0),
    "summer": (1.0, 3, 1.05),
    "autumn": (.85, 2, 1.1),
}


def _season_growth(
    year: int, season: str, count: int, maximum: int, season_index: int,
    origin: Point, heading: float, girth: float, palette: Palette, wood: str,
    bounds: tuple[float, float, float, float], detail: float,
    private: int = 0, maximum_private: int = 0, theme: Theme | None = None,
) -> str:
    ratio = _ratio(count, maximum)
    iterations = max(1, round((3 + 3.6 * ratio) * detail**.4))
    rng = random.Random(year * 4 + season_index)
    segments, leaves = lsystem.turtle(lsystem.expand(iterations), heading, rng)
    if not segments or not leaves:
        raise RuntimeError(f"No drawable seasonal growth for {season} {year}")
    coordinates = [
        (x, y)
        for segment in segments
        for x, y in ((segment[0], segment[1]), (segment[2], segment[3]))
    ]
    reach = max(math.hypot(x, y) for x, y in coordinates)
    scale = (34 + 62 * ratio) / reach
    left, top, right, bottom = bounds
    if not (left < origin[0] < right and top < origin[1] < bottom):
        raise RuntimeError(f"Seasonal growth origin is outside the canvas for {season} {year}")
    min_x, max_x = min(x for x, _ in coordinates), max(x for x, _ in coordinates)
    min_y, max_y = min(y for _, y in coordinates), max(y for _, y in coordinates)
    # Keep unusually tall or wide growth inside the artwork, away from its header and legend.
    margin = 4
    for distance, extent in (
        (origin[0] - left - margin, -min_x), (right - origin[0] - margin, max_x),
        (origin[1] - top - margin, -min_y), (bottom - origin[1] - margin, max_y),
    ):
        if extent > 0:
            scale = min(scale, max(distance, 0) / extent)

    def transform(x: float, y: float) -> Point:
        return (round(origin[0] + scale * x, 1), round(origin[1] + scale * y, 1))

    paths: dict[int, list[str]] = {}
    ends: dict[int, Point] = {}
    for x1, y1, x2, y2, forks in segments:
        start, end = transform(x1, y1), transform(x2, y2)
        move = "" if ends.get(forks) == start else f"M{start[0]} {start[1]}"
        paths.setdefault(forks, []).append(f"{move}L{end[0]} {end[1]}")
        ends[forks] = end

    title = f"{season} {year}: {count} public commit contributions, {private} private contributions"
    parts = [
        f'<g class="season" data-season="{season}" data-commits="{count}" data-private="{private}">'
        f"<title>{esc(title)}</title>"
    ]
    thickness = min(girth * .85, 1.3 + 2.4 * ratio)
    for forks, commands in sorted(paths.items()):
        stroke = max(.45, thickness * lsystem.WIDTH_DECAY**forks)
        parts.append(
            f'<path d="{"".join(commands)}" fill="none" stroke="{wood}" '
            f'stroke-width="{stroke:.2f}" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    if count > 0:                       # seasons without public commits stay bare
        share, cluster, size = FOLIAGE[season]
        if detail < .5:
            cluster = 1
        tips = rng.sample(leaves, max(1, round(len(leaves) * share)))
        colours = palette[1]
        spread = 1.6 + 2.2 * ratio
        dots: dict[tuple[str, float], list[str]] = {}
        for x, y, _ in tips:
            tx, ty = transform(x, y)
            for leaf in range(cluster):
                if leaf:
                    lx = min(max(tx + rng.gauss(0, spread), left), right)
                    ly = min(max(ty + rng.gauss(0, spread), top), bottom)
                else:
                    lx, ly = tx, ty
                key = (rng.choice(colours), rng.choice((.8, 1.0, 1.3)))
                dots.setdefault(key, []).append(f"M{lx:.1f} {ly:.1f}h0")
        parts.append('<g class="leaves" filter="url(#glow)">')
        for (colour, weight), points in sorted(dots.items()):
            parts.append(
                f'<path d="{"".join(points)}" stroke="{colour}" stroke-width="{(1.9 + 1.3 * ratio) * size * weight:.1f}" '
                f'stroke-linecap="round" opacity=".9"/>'
            )
        parts.append("</g>")
    if private > 0 and theme is not None:
        tips_xy = [transform(x, y) for x, y, _ in leaves]
        ratio_private = _ratio(private, maximum_private)
        glow = max(2, round((2 + 11 * ratio_private) * detail))
        parts.append(_fireflies(tips_xy, glow, theme, rng, bounds))
    parts.append("</g>")
    return "".join(parts)


def _legend(seasons: tuple[str, ...], palettes: dict[str, Palette], tok: dict[str, str], y: float,
            show_private: bool = False) -> str:
    parts = []
    for index, season in enumerate(seasons):
        x = 34 + index * 110
        parts.append(f'<g class="legend-marker" data-legend-season="{season}">')
        for marker, colour in enumerate(palettes[season][1]):
            cx = x + 6 + 6 * (marker - 1)
            if season == "winter":
                parts.append(
                    f'<path d="M{cx - 2} {y}h4M{cx} {y - 2}v4" fill="none" '
                    f'stroke="{colour}" stroke-width="1.5" stroke-linecap="round"/>'
                )
            elif season == "summer":
                parts.append(
                    f'<ellipse cx="{cx}" cy="{y}" rx="3" ry="2" fill="{colour}" '
                    f'transform="rotate(-35 {cx} {y})"/>'
                )
            elif season == "autumn":
                parts.append(
                    f'<path d="M{cx} {y - 3}l3 3l-3 3l-3 -3Z" fill="{colour}"/>'
                )
            else:
                parts.append(f'<circle cx="{cx}" cy="{y}" r="2.7" fill="{colour}"/>')
        parts.append("</g>")
        parts.append(_text(x + 20, y + 4, season, tok["sub"], 12))
    if show_private:
        parts.append(f'<path d="{_star_d(480, y, 6)}" fill="{tok["mint"]}"/>')
        parts.append(_text(494, y + 4, "private (count only)", tok["sub"], 12))
    return "".join(parts)


def validate_history(years: list[dict], seasons: tuple[str, ...]) -> list[int]:
    if not years:
        raise ValueError("Commit history has no season-years")
    if any(isinstance(year["year"], bool) or not isinstance(year["year"], int) for year in years):
        raise ValueError("Commit history season-years must be integers")
    if any(a["year"] >= b["year"] for a, b in zip(years, years[1:])):
        raise ValueError("Commit history season-years must be strictly increasing")

    totals = []
    for year in years:
        if set(year["seasons"]) != set(seasons):
            raise ValueError(f"Invalid seasons in season-year {year['year']}")
        counts = [(year["seasons"][season]["public"], year["seasons"][season]["private"])
                  for season in seasons]
        if any(isinstance(n, bool) or not isinstance(n, int) or n < 0 for pair in counts for n in pair):
            raise ValueError(f"Invalid contribution count in season-year {year['year']}")
        # a limb's size: public commits plus a quarter of the private contributions
        totals.append(sum(public + PRIVATE_WEIGHT * private for public, private in counts))
    return totals


def render_with(history: dict, theme: Theme, seasons: tuple[str, ...], summary: str) -> str:
    for detail in (1.0, .75, .5, .25, .1, .05):
        image = _render(history, theme, seasons, summary, detail)
        if len(image.encode("utf-8")) < lsystem.MAX_BYTES:
            return image
    raise OverflowError(
        f"Commit tree exceeds the {lsystem.MAX_BYTES:,}-byte image limit even at minimum detail"
    )


def _render(history: dict, theme: Theme, seasons: tuple[str, ...], summary: str, detail: float) -> str:
    years = history["years"]
    totals = validate_history(years, seasons)
    maximum_year = max(totals)
    maximum_season = max(year["seasons"][season]["public"] for year in years for season in seasons)
    maximum_private = max(year["seasons"][season]["private"] for year in years for season in seasons)
    has_private = maximum_private > 0

    tok = TOKENS[theme.name]
    palettes: dict[str, Palette] = {
        season: (colours, colours) for season, colours in LEAVES[theme.name].items()
    }
    bark_dark, bark_light, limb_colour = tok["bark0"], tok["bark1"], tok["wood"]

    width = 900
    height = 588 + max(0, 18 * (len(years) - 1) - 196)
    canvas_h = height + 18
    centre, base, top = width / 2, height - 116, 214
    rng = random.Random(years[0]["year"])

    through = date.fromisoformat(history["through"])
    through_text = f"{through.day} {MONTHS[through.month - 1]} {through.year}"
    title = f"Commit tree for {history['login']}: {summary}"
    description = (
        "Each active season-year is a limb with seasonal foliage. "
        "The oldest year is at the roots, the newest at the crown, and empty years are knots. "
        "Winter starts in the previous December. "
        f"Sizes use a logarithmic scale; private work counts for a quarter. Counts through {through_text} UTC."
    )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{canvas_h}" '
        f'viewBox="0 0 {width} {canvas_h}" role="img" aria-label="{esc(title)}">',
        f"<title>{esc(title)}</title>",
        f"<desc>{esc(description)}</desc>",
        "<defs>"
        f'<linearGradient id="plate" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{tok["plate_a"]}"/>'
        f'<stop offset="1" stop-color="{tok["plate_b"]}"/></linearGradient>'
        f'<linearGradient id="bark" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{bark_dark}"/>'
        f'<stop offset=".55" stop-color="{bark_light}"/><stop offset="1" stop-color="{bark_dark}"/></linearGradient>'
        f'<linearGradient id="limb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{bark_light}"/>'
        f'<stop offset="1" stop-color="{limb_colour}"/></linearGradient>'
        '<filter id="glow"><feGaussianBlur stdDeviation=".9" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        "</defs>"
        "<style>"
        "@keyframes sway{0%,100%{transform:rotate(-.5deg)}50%{transform:rotate(.5deg)}}"
        "@keyframes twinkle{0%,100%{opacity:.35}50%{opacity:1}}"
        ".limb{animation:sway 9s ease-in-out infinite}"
        ".ff{animation:twinkle 3.6s ease-in-out infinite}"
        "@media(prefers-reduced-motion:reduce){.limb,.ff{animation:none}}"
        "</style>",
    ]

    # Canvas-space plate and Meridian Astrolabe chrome
    line_col = tok["line"]
    parts.append(
        f'<rect x="10.5" y="0.5" width="879" height="{canvas_h - 1}" rx="14" '
        f'fill="url(#plate)" stroke="{tok["border"]}"/>'
        f'<path d="M24 34V15h19 M857 15h19v19 M24 {canvas_h - 26}v19h19 M857 {canvas_h - 7}h19v-19" '
        f'fill="none" stroke="{line_col}" stroke-width=".8"/>'
        f'<path d="M117.4 359.3A340 340 0 0 1 782.6 359.3" fill="none" stroke="{line_col}" stroke-width=".8" opacity=".5"/>'
        f'<path d="M135 363.1A322 322 0 0 1 765 363.1" fill="none" stroke="{line_col}" stroke-width=".8" stroke-dasharray="1 3" opacity=".7"/>'
        f'<path d="M215.1 344.5A250 250 0 0 1 684.9 344.5" fill="none" stroke="{line_col}" stroke-width=".8" opacity=".18"/>'
        f'<path d="{_degree_ticks()}" fill="none" stroke="{line_col}" stroke-width=".8" opacity=".5"/>'
    )
    for mx, my, lit in MOONS:
        parts.append(
            f'<circle cx="{mx:g}" cy="{my:g}" r="4" fill="none" stroke="{line_col}" stroke-width=".8"/>'
            f'<path d="{lit}" fill="{line_col}"/>'
        )
    bg_star_d = "".join(_star_d(sx, sy, ss) for sx, sy, ss in BG_STARS)
    parts.append(f'<path d="{bg_star_d}" fill="{line_col}" opacity=".7"/>')

    subtitle = (
        "Each active season-year grows a limb; mint stars are private work."
        if has_private
        else "Each active season-year grows a limb, with foliage for its seasons."
    )
    parts.append(_text(34, 42, "Commit Garden", tok["title"], 26))
    parts.append(f'<path d="M35 51h56" fill="none" stroke="{tok["mint"]}" stroke-width="2"/>')
    parts.append(_text(34, 70, subtitle, tok["sub"], 12))

    # Tree-space geometry (unchanged coordinates, translated down by DY)
    spacing = (base - 62 - top) / max(len(years) - 1, 1)
    anchors = [top if len(years) == 1 else base - 62 - index * spacing for index in range(len(years))]

    # Each limb grows on the lighter side of the tree, and the trunk leans away from it.
    sides: dict[int, int] = {}
    weight = 0.0
    for index, total in enumerate(totals):
        if total:
            side = -1 if weight >= 0 else 1
            if sides and abs(weight) < .35:
                side = -list(sides.values())[-1]
            sides[index] = side
            weight += side * _ratio(total, maximum_year)
    knots = [(centre, base + 2.0), (centre - 3.0, base - 30.0)]
    drift, slope = -3.0, 0.0
    for index, y in enumerate(anchors):
        drift += slope * (knots[-1][1] - y)
        drift = max(-26.0, min(26.0, drift))
        knots.append((centre + drift, y))
        if index in sides:
            slope = slope * .4 - sides[index] * (.08 + .2 * _ratio(totals[index], maximum_year)) + rng.uniform(-.03, .03)

    def spline(y: float) -> float:
        for (x1, y1), (x2, y2) in zip(knots, knots[1:]):
            if y >= y2:
                return x1 + (x2 - x1) * (y1 - y) / (y1 - y2)
        return knots[-1][0]

    crown = knots[-1][1]
    trunk = [(spline(y), y) for y in (base + 2 + (crown - base - 2) * step / 200 for step in range(201))]
    for _ in range(3):  # round the corners off the leaning trunk
        trunk = [
            (sum(x for x, _ in trunk[max(i - 6, 0):i + 7]) / len(trunk[max(i - 6, 0):i + 7]), y)
            for i, (_, y) in enumerate(trunk)
        ]

    def trunk_x(y: float) -> float:
        return min(trunk, key=lambda point: abs(point[1] - y))[0]

    rows = []
    limbs = []
    for index, (year, total, y) in enumerate(zip(years, totals, anchors)):
        x = trunk_x(y)
        rows.append((year, total, x, y))
        if total:
            limbs.append((index, year, total, x, y))

    branches = []
    for order, (index, year, total, x, y) in enumerate(limbs):
        ratio = _ratio(total, maximum_year)
        side = sides[index]
        height_fraction = .5 if len(years) == 1 else index / (len(years) - 1)
        leader = order == len(limbs) - 1 and len(limbs) > 1
        lean = (12 if leader else 60 - 30 * height_fraction) + rng.uniform(-5, 5)
        length = (56 + 122 * ratio) * (1 - .25 * height_fraction)

        def direction(degrees: float) -> Point:
            return (side * math.sin(math.radians(degrees)), -math.cos(math.radians(degrees)))

        # Limbs leave the trunk reaching outwards, then turn up towards the light.
        out, aim, up = direction(lean + 16), direction(lean), direction(max(lean - 26, 0))
        # Leave room inside the artwork for the foliage at the limb's tip.
        length = min(length, (y - 84 - 34) / -aim[1], (width / 2 - 54) / abs(aim[0] or 1))
        end = (x + aim[0] * length, y + aim[1] * length)
        c1 = (x + out[0] * length * .4, y + out[1] * length * .4)
        c2 = (end[0] - up[0] * length * .32, end[1] - up[1] * length * .32)
        curve = [_bezier((x, y), c1, c2, end, step / 16) for step in range(17)]
        thickness = 2.6 + 5 * ratio
        widths = [.9 + (thickness - .9) * (1 - step / 16) ** 1.3 for step in range(17)]
        motion_rng = random.Random(year["year"] * 97)
        duration = 7 + motion_rng.uniform(0, 3)
        delay = motion_rng.uniform(0, duration)
        public_total = sum(year["seasons"][s]["public"] for s in seasons)
        private_total = sum(year["seasons"][s]["private"] for s in seasons)
        label = (f"{year['year']} season-year: {public_total} public commit contributions, "
                 f"{private_total} private contributions")
        branch = [
            f'<g class="limb" data-year="{year["year"]}" data-commits="{total}" data-anchor-y="{y:.1f}" '
            f'style="transform-origin:{x:.1f}px {y:.1f}px;animation-duration:{duration:.1f}s;'
            f'animation-delay:-{delay:.1f}s"><title>{esc(label)}</title>',
            _ribbon(curve, widths, "url(#limb)"),
        ]
        active = [
            (season, year["seasons"][season]["public"], year["seasons"][season]["private"])
            for season in seasons
            if year["seasons"][season]["public"] or year["seasons"][season]["private"]
        ]
        # The year's last season carries the limb on; earlier ones fork off on alternating sides.
        for slot, (season, count, private) in enumerate(active):
            last = slot == len(active) - 1
            t = 1.0 if last else .34 + .5 * slot / max(len(active) - 2, 1) + rng.uniform(-.03, .03)
            if len(active) == 2 and not last:
                t = .55 + rng.uniform(-.03, .03)
            position = round(min(t, 1.0) * 16)
            origin = curve[position]
            a, b = curve[max(position - 1, 0)], curve[min(position + 1, 16)]
            heading = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            if not last:
                fork = -side if slot % 2 == 0 else side
                heading += fork * (42 + rng.uniform(-6, 6))
            branch.append(_season_growth(
                year["year"], season, count, maximum_season, seasons.index(season),
                origin, heading, widths[position], palettes[season], limb_colour,
                (20, 84, width - 20, base - 12), detail,
                private, maximum_private, theme,
            ))
        branch.append("</g>")
        branches.append("".join(branch))

    # The trunk's girth carries the combined width of all limbs above it.
    limb_widths = [(y, 2.6 + 5 * _ratio(total, maximum_year)) for _, _, total, _, y in limbs]
    widths = [
        math.sqrt(2.4**2 + sum(w**2 for limb_y, w in limb_widths if limb_y < y)) * 1.05
        + 22 * math.exp(-(base - y) / 16)
        for _, y in trunk
    ]

    parts.append(f'<g transform="translate(0 {DY})">')
    for angle, length, root_width in ((188, 46, 9), (168, 30, 6), (-8, 50, 10), (12, 28, 6), (178, 20, 5), (2, 18, 5)):
        end = (centre + math.cos(math.radians(angle)) * length, base + 5 + abs(math.sin(math.radians(angle))) * 4)
        start = (centre + math.cos(math.radians(angle)) * 6, base - 10)
        bend = (centre + math.cos(math.radians(angle)) * length * .45, base + 1)
        line = [_bezier(start, bend, bend, end, step / 14) for step in range(15)]
        parts.append(_ribbon(line, [root_width * (1 - step / 15) + .6 for step in range(15)], "url(#bark)"))
    parts.extend(branches)
    tip_x, tip_y = trunk[-1]
    parts.append(
        f'<g class="trunk">{_ribbon(trunk, widths, "url(#bark)")}'
        f'<circle cx="{tip_x:.1f}" cy="{tip_y:.1f}" r="{widths[-1] / 2:.1f}" fill="{bark_light}"/></g>'
    )

    for offset, colour, opacity in (
        (-.30, bark_dark, .55),
        (-.05, bark_dark, .35),
        (.18, bark_dark, .45),
        (-.38, tok["mint"], .18),
    ):
        fibre_rng = random.Random(int(offset * 100))
        line = []
        for index in range(0, len(trunk) - 30, 3):
            (x, y), w = trunk[index], widths[index]
            a, b = trunk[max(index - 1, 0)], trunk[min(index + 1, len(trunk) - 1)]
            norm = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            nx, ny = -(b[1] - a[1]) / norm, (b[0] - a[0]) / norm
            wobble = offset + fibre_rng.uniform(-.03, .03)
            line.append(f"{x + nx * w * wobble:.1f} {y + ny * w * wobble:.1f}")
        parts.append(
            f'<path d="M{"L".join(line)}" fill="none" stroke="{colour}" stroke-width=".7" '
            f'stroke-linecap="round" opacity="{opacity}"/>'
        )

    for year, total, x, y in rows:
        if not total:
            label = f"{year['year']} season-year: no contributions"
            parts.append(
                f'<g class="quiet-year" data-year="{year["year"]}" data-commits="0" data-anchor-y="{y:.1f}">'
                f'<title>{esc(label)}</title><ellipse cx="{x:.1f}" cy="{y:.1f}" rx="2.4" ry="3.6" '
                f'fill="{bark_dark}" stroke="{bark_light}" stroke-width=".6" opacity=".9"/></g>'
            )
    if not maximum_year:
        parts.append(_text(width / 2, 130, "No contributions recorded yet.", tok["sub"], 13, anchor="middle"))

    hy = base + 11
    parts.append(
        f'<path d="M34 {hy}L120 {hy - 3}H372L382 {hy}L372 {hy + 3}H120Z'
        f'M866 {hy}L780 {hy - 3}H528L518 {hy}L528 {hy + 3}H780Z" '
        f'fill="none" stroke="{tok["metal"]}" stroke-width="1"/>'
        f'<path d="M394 {hy - 5}l5 5l-5 5l-5-5zM506 {hy - 5}l5 5l-5 5l-5-5z" '
        f'fill="{tok["mint"]}" stroke="{tok["metal"]}" stroke-width="1"/>'
    )
    parts.append(_legend(seasons, palettes, tok, base + 36, has_private))
    parts.append(_text(34, base + 66, summary, tok["title"], 13, weight="bold"))
    parts.append("</g></svg>")
    return "".join(parts)


def render(history: dict, theme: Theme) -> str:
    """Render the tree for one theme."""
    return render_with(history, theme, HISTORY_SEASONS, history_summary(history))
