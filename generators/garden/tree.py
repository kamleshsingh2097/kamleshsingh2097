"""Render the commit tree as a self-contained SVG (one per colour theme).

Reading the picture
  * one limb per active season-year - the oldest at the roots, the newest in the crown
  * foliage follows the seasons and grows with *public* commits (log scale)
  * private contributions are drawn separately, as glowing cyan fireflies
  * years without any activity leave a knot on the trunk

Public work leads the design: a limb's length counts private activity at only a
quarter of its weight, so a large pile of tiny private commits barely moves it.
"""

from __future__ import annotations

import math
import random

from ..theme import FONT, Theme, esc, text
from . import lsystem
from .history import SEASONS, summary, validate_history

W, H = 900, 680
GROUND_Y = 570
CROWN_Y = 118
LOWEST_ATTACH = GROUND_Y - 70
HIGHEST_ATTACH = CROWN_Y + 72
TOP_LIMIT = 98               # limbs are shortened so they never reach the title area
MAX_BYTES = 900_000          # GitHub is happier with images below ~1 MB

PRIVATE_WEIGHT = 0.25        # how much private activity counts towards limb length
SEASON_POS = {"winter": 0.36, "spring": 0.56, "summer": 0.76, "autumn": 0.95}
# leaves per growing tip, leaf size multiplier
FOLIAGE = {"winter": (1, 0.8), "spring": (2, 1.0), "summer": (3, 1.0), "autumn": (2, 1.1)}

Point = tuple[float, float]


# ------------------------------------------------------------------- geometry

def _ratio(value: float, maximum: float) -> float:
    """Log-scaled share of the maximum, 0..1."""
    if maximum <= 0 or value <= 0:
        return 0.0
    return math.log1p(value) / math.log1p(maximum)


def _bezier(p: tuple[Point, Point, Point, Point], t: float) -> Point:
    u = 1 - t
    return (
        u**3 * p[0][0] + 3 * u * u * t * p[1][0] + 3 * u * t * t * p[2][0] + t**3 * p[3][0],
        u**3 * p[0][1] + 3 * u * u * t * p[1][1] + 3 * u * t * t * p[2][1] + t**3 * p[3][1],
    )


def _heading_at(p, t: float) -> float:
    """Direction of the curve at t in degrees (0 = up, clockwise positive)."""
    a, b = _bezier(p, max(t - 0.02, 0)), _bezier(p, min(t + 0.02, 1))
    return math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1])))


def _ribbon(points: list[Point], widths: list[float], fill: str, opacity: float = 1.0) -> str:
    """A filled band that follows `points` and is `widths[i]` wide at each of them."""
    left, right = [], []
    for i, (x, y) in enumerate(points):
        ax, ay = points[max(i - 1, 0)]
        bx, by = points[min(i + 1, len(points) - 1)]
        norm = math.hypot(bx - ax, by - ay) or 1.0
        nx, ny = -(by - ay) / norm * widths[i] / 2, (bx - ax) / norm * widths[i] / 2
        left.append(f"{x + nx:.1f} {y + ny:.1f}")
        right.append(f"{x - nx:.1f} {y - ny:.1f}")
    d = "M" + "L".join(left) + "L" + "L".join(reversed(right)) + "Z"
    extra = f' opacity="{opacity}"' if opacity < 1 else ""
    return f'<path d="{d}" fill="{fill}"{extra}/>'


def _trunk_x(y: float) -> float:
    """The trunk leans gently left and right as it climbs."""
    return W / 2 + 9 * math.sin((GROUND_Y - y) / 95.0)


def _trunk_width(y: float) -> float:
    t = (GROUND_Y - y) / (GROUND_Y - (HIGHEST_ATTACH - 22))
    return 30 * (1 - min(max(t, 0), 1)) ** 0.8 + 6


def _limb_curve(x: float, y: float, side: int, angle: float, length: float):
    """Four bezier control points for a limb that starts level and curls upward."""
    a = math.radians(angle)
    a_start = min(a + 0.45, 1.45)
    d_end = (side * math.sin(a), -math.cos(a))
    d_start = (side * math.sin(a_start), -math.cos(a_start))
    return (
        (x, y),
        (x + 0.40 * length * d_start[0], y + 0.40 * length * d_start[1]),
        (x + 0.75 * length * d_end[0], y + 0.75 * length * d_end[1] - 0.05 * length),
        (x + length * d_end[0], y + length * d_end[1]),
    )


# ------------------------------------------------------------------- drawing

def _wood(twig: lsystem.Twig, colour: str, thickness: float) -> str:
    """All wood segments of a twig, one <path> per thickness level."""
    by_depth: dict[int, list[str]] = {}
    for x1, y1, x2, y2, depth in twig.segments:
        by_depth.setdefault(depth, []).append(f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}")
    parts = []
    for depth, commands in sorted(by_depth.items()):
        width = max(0.6, 2.4 * (0.7 ** depth)) * thickness
        parts.append(
            f'<path d="{"".join(commands)}" stroke="{colour}" stroke-width="{width:.2f}" '
            f'stroke-linecap="round" fill="none"/>'
        )
    return "".join(parts)


def _leaves(twig: lsystem.Twig, season: str, colours: tuple[str, ...],
            ratio: float, rng: random.Random, detail: float) -> str:
    per_tip, size = FOLIAGE[season]
    per_tip = max(1, round(per_tip * detail))
    scale = size * (0.8 + 0.5 * ratio)
    buckets: dict[str, list[str]] = {}
    for x, y, heading in twig.tips:
        for _ in range(per_tip):
            lx, ly = x + rng.gauss(0, 3.0), y + rng.gauss(0, 3.0)
            colour = rng.choice(colours)
            if season == "winter":              # frosty round buds
                shape = f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="{1.9 * scale:.1f}"/>'
            else:                               # leaves
                angle = heading + rng.uniform(-70, 70)
                shape = (f'<ellipse cx="{lx:.1f}" cy="{ly:.1f}" rx="{3.6 * scale:.1f}" '
                         f'ry="{1.9 * scale:.1f}" transform="rotate({angle:.0f} {lx:.1f} {ly:.1f})"/>')
            buckets.setdefault(colour, []).append(shape)
    return "".join(f'<g fill="{c}" opacity="0.92">{"".join(s)}</g>' for c, s in buckets.items())


def _fireflies(cx: float, cy: float, radius: float, count: int,
               theme: Theme, rng: random.Random) -> str:
    """Glowing dots scattered around (cx, cy). Twinkling is CSS, so it honours reduced motion."""
    dots = []
    for _ in range(count):
        # re-roll positions outside the drawing area (clamping would pile dots on one line)
        for _attempt in range(8):
            angle = rng.uniform(0, math.tau)
            dist = radius * math.sqrt(rng.random())
            x, y = cx + math.cos(angle) * dist, cy + math.sin(angle) * dist
            if 14 <= x <= W - 14 and 76 <= y <= GROUND_Y - 14:
                break
        else:
            continue
        size = rng.uniform(1.3, 2.3)
        delay, period = rng.uniform(0, 4), rng.uniform(2.6, 4.6)
        dots.append(
            f'<g class="ff" style="animation-delay:-{delay:.1f}s;animation-duration:{period:.1f}s">'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size * 2.6:.1f}" fill="{theme.firefly}" opacity="0.22"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size:.1f}" fill="{theme.firefly}"/></g>'
        )
    return "".join(dots)


def _legend(theme: Theme, y: float) -> str:
    parts = []
    x = 28.0
    for season in SEASONS:
        for k, colour in enumerate(theme.seasons[season]):
            parts.append(f'<circle cx="{x + 4 + k * 9:.1f}" cy="{y:.1f}" r="3.6" fill="{colour}"/>')
        parts.append(text(x + 34, y + 4, season, theme.text, 11, weight="bold"))
        x += 112
    parts.append(f'<circle cx="{x + 6:.1f}" cy="{y:.1f}" r="8" fill="{theme.firefly}" opacity="0.22"/>')
    parts.append(f'<circle cx="{x + 6:.1f}" cy="{y:.1f}" r="3" fill="{theme.firefly}"/>')
    parts.append(text(x + 22, y + 4, "private contributions (count only)", theme.text, 11, weight="bold"))
    return "".join(parts)


# --------------------------------------------------------------------- render

def _render(history: dict, theme: Theme, detail: float) -> str:
    years = history["years"]
    n = len(years)

    def pub(entry): return sum(s["public"] for s in entry["seasons"].values())
    def priv(entry): return sum(s["private"] for s in entry["seasons"].values())

    weights = [pub(e) + PRIVATE_WEIGHT * priv(e) for e in years]
    max_weight = max(weights)
    max_public = max(s["public"] for e in years for s in e["seasons"].values())
    max_private = max(s["private"] for e in years for s in e["seasons"].values())

    summary_text = summary(history)
    body: list[str] = []
    knots: list[str] = []
    labels: list[str] = []
    wood: list[str] = []
    foliage: list[str] = []
    lights: list[str] = []

    for i, entry in enumerate(years):
        frac = i / (n - 1) if n > 1 else 0.0
        y = LOWEST_ATTACH - frac * (LOWEST_ATTACH - HIGHEST_ATTACH)
        tx = _trunk_x(y)
        side = -1 if i % 2 == 0 else 1
        year = entry["year"]
        active = weights[i] > 0

        # year label sits on the side of the trunk opposite the limb
        label_x = tx - side * (_trunk_width(y) / 2 + 9)
        labels.append(text(label_x, y + 3.5, str(year), theme.muted, 10,
                           anchor="start" if side == -1 else "end", halo=theme.bg))

        if not active:
            knot_x = tx + side * (_trunk_width(y) / 2 - 1)
            knots.append(
                f'<g><title>{year}: no contributions</title>'
                f'<ellipse cx="{knot_x:.1f}" cy="{y:.1f}" rx="6" ry="4.5" fill="{theme.knot}"/>'
                f'<ellipse cx="{knot_x:.1f}" cy="{y:.1f}" rx="2.6" ry="1.7" fill="{theme.bark}"/></g>'
            )
            continue

        ratio_w = _ratio(weights[i], max_weight)
        angle = 66 - (66 - 16) * (frac ** 1.3) if n > 1 else 40
        envelope = 0.7 + 0.3 * math.sin(math.pi * (0.1 + 0.85 * frac))
        length = envelope * (95 + 200 * ratio_w)
        length = min(length, (y - TOP_LIMIT) / math.cos(math.radians(angle)), 380)
        length = max(length, 40)
        curve = _limb_curve(tx, y, side, angle, length)

        steps = 18
        points = [_bezier(curve, k / steps) for k in range(steps + 1)]
        base_width = 5 + 7 * ratio_w
        widths = [base_width * (1 - k / steps) ** 0.9 + 1.6 for k in range(steps + 1)]
        wood.append(_ribbon(points, widths, theme.bark))

        for s_index, season in enumerate(SEASONS):
            counts = entry["seasons"][season]
            public, private = counts["public"], counts["private"]
            if public == 0 and private == 0:
                continue
            seed = year * 10 + s_index
            rng = random.Random(seed)
            t = SEASON_POS[season]
            ox, oy = _bezier(curve, t)
            tangent = _heading_at(curve, t)
            lean = math.copysign(min(abs(tangent), 25), tangent)   # bend towards upright
            heading = tangent - lean + (16 if s_index % 2 == 0 else -16)
            centre = (ox, oy - 14)

            title = (f"{season} {year}: {public} public commit contributions, "
                     f"{private} private contributions")
            if public > 0:
                ratio_s = _ratio(public, max_public)
                iterations = 4 + (ratio_s > 0.5)
                if detail < 0.7:
                    iterations = max(2, iterations - 1)
                step = 9 + 7 * ratio_s
                twig = lsystem.grow(iterations, (ox, oy), heading, step, seed)
                thickness = 0.8 + 0.4 * ratio_s
                foliage.append(
                    f'<g class="season" data-year="{year}" data-season="{season}" '
                    f'data-public="{public}" data-private="{private}"><title>{esc(title)}</title>'
                    f'{_wood(twig, theme.bark, thickness)}'
                    f'{_leaves(twig, season, theme.seasons[season], ratio_s, rng, detail)}</g>'
                )
                reach = step * 2.6
                rad = math.radians(heading)
                centre = (ox + math.sin(rad) * reach, oy - math.cos(rad) * reach)

            if private > 0:
                ratio_p = _ratio(private, max_private)
                count = max(2, round((2 + 11 * ratio_p) * detail))
                lights.append(
                    f'<g class="private" data-year="{year}" data-season="{season}" '
                    f'data-private="{private}">{_fireflies(centre[0], centre[1], 20 + 16 * ratio_p, count, theme, rng)}</g>'
                )

    # ---- assemble (back to front): panel, ground, trunk, limbs, knots, foliage, lights, text
    trunk_ys = [GROUND_Y + 4 - k * (GROUND_Y + 4 - (HIGHEST_ATTACH - 22)) / 24 for k in range(25)]
    trunk_pts = [(_trunk_x(yy), yy) for yy in trunk_ys]
    trunk_widths = [_trunk_width(yy) for yy in trunk_ys]
    shine_pts = [(px - w * 0.2, py) for (px, py), w in zip(trunk_pts, trunk_widths)]
    shine_widths = [w * 0.22 for w in trunk_widths]

    roots = []
    for direction, spread in ((-1, 52), (1, 60), (-1, 28), (1, 30)):
        pts = [(W / 2 + direction * spread * (k / 5) ** 0.9, GROUND_Y + 2 + 11 * (k / 5) ** 0.6) for k in range(6)]
        roots.append(_ribbon(pts, [14 - 2 * k for k in range(6)], theme.bark))

    body.append(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="14" '
                f'fill="{theme.bg}" stroke="{theme.border}"/>')
    body.append(f'<ellipse cx="{W / 2}" cy="{GROUND_Y + 12}" rx="330" ry="20" fill="{theme.ground}"/>')
    body.extend(roots)
    body.append(_ribbon(trunk_pts, trunk_widths, theme.bark))
    body.append(_ribbon(shine_pts, shine_widths, theme.bark_light, 0.45))
    body.extend(wood)
    body.extend(knots)
    body.extend(foliage)
    body.extend(lights)
    body.extend(labels)
    body.append(text(28, 38, "Commit garden", theme.text, 18, weight="bold"))
    body.append(_legend(theme, H - 62))
    body.append(text(28, H - 36, summary_text, theme.muted, 12))
    body.append(text(28, H - 16, "One limb per active season-year: oldest at the roots, newest in the crown. "
                     "Knots mark quiet years.", theme.muted, 10))

    description = (f"A tree grown from contribution history. {summary_text}. "
                   "Each active season-year is a limb with seasonal foliage for public commits and "
                   "cyan fireflies for private contributions; empty years are knots.")
    style = (
        "@media (prefers-reduced-motion: no-preference){"
        ".ff{animation:twinkle 3.6s ease-in-out infinite}}"
        "@keyframes twinkle{0%,100%{opacity:.35}50%{opacity:1}}"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-labelledby="t d" font-family="{FONT}">'
        f'<title id="t">Commit garden</title><desc id="d">{esc(description)}</desc>'
        f"<style>{style}</style>" + "".join(body) + "</svg>\n"
    )


def render(history: dict, theme: Theme) -> str:
    """Render the tree; thins the foliage if the SVG would be too heavy."""
    validate_history(history)
    svg = ""
    for detail in (1.0, 0.65, 0.4):
        svg = _render(history, theme, detail)
        if len(svg.encode("utf-8")) <= MAX_BYTES:
            break
    return svg
