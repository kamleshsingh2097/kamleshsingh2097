"""Draw the hearthfire: a night clearing with a ring of standing stones and a fire whose flames
are tinted by the last few ingredients visitors tossed in.

The picture is one self-contained SVG per theme. The newest ingredient makes the tallest flame in
the middle; older ones burn on either side, smaller. Spring water doses the fire down to glowing
coals. Cyan sparks rising from the fire stand for private contributions, like the fireflies in
the commit tree. Movement is CSS and switches off for visitors who prefer reduced motion.
No filters are used, so the picture looks the same in every renderer.
"""

from __future__ import annotations

import math
import random

from ..theme import FONT, Theme, esc, text
from .ingredients import INGREDIENTS, POT_SIZE, Ingredient

W, H = 900, 432
HORIZON_Y = 346             # where the clearing ends and the footer panel begins
FIRE_X, BASE_Y = W / 2, 308

# simplified Elder Futhark runes (a real, public alphabet), drawn as strokes around (0, 0)
RUNES = (
    "M0 7V-7M0-3L5-8M0 1L5-4",           # fehu
    "M-3 7V-7L3-2V7",                    # uruz
    "M-3 7V-7M-3-4L3 0L-3 4",            # thurisaz
    "M-3 7V-7M-3-7L3-3M-3-2L3 2",        # ansuz
    "M-3 7V-7L3-4L-3 0L3 7",             # raidho
    "M3-5L-3 0L3 5",                     # kenaz
    "M-4-6L4 6M4-6L-4 6",                # gebo
    "M-3 7V-7L3-4L-3 0",                 # wunjo
)

TONGUES = (   # (x offset, relative height, width) for the newest ingredient first
    (0, 1.00, 60), (38, 0.78, 48), (-38, 0.78, 48), (70, 0.56, 38), (-70, 0.56, 38),
)


def _blob(cx: float, cy: float, rx: float, ry: float, rng: random.Random, points: int = 9) -> str:
    """An irregular rounded rock outline around (cx, cy)."""
    pts = []
    for k in range(points):
        a = math.tau * k / points
        j = rng.uniform(0.82, 1.08)
        pts.append(f"{cx + math.cos(a) * rx * j:.1f} {cy + math.sin(a) * ry * j:.1f}")
    return "M" + "L".join(pts) + "Z"


def _flame_path(cx: float, base: float, width: float, height: float, lean: float) -> str:
    """A rounded teardrop whose tip curls a little, like a real flame."""
    w = width / 2
    tip_x = cx + lean
    return (f"M{cx - w:.1f} {base:.1f}"
            f"C{cx - w * 1.55:.1f} {base - height * .30:.1f} {cx - w * .95:.1f} {base - height * .66:.1f} {tip_x - lean * .3:.1f} {base - height:.1f}"
            f"C{cx + w * .15:.1f} {base - height * .72:.1f} {cx + w * 1.7:.1f} {base - height * .50:.1f} {cx + w:.1f} {base:.1f}Z")


def _look(state: list[Ingredient]) -> tuple[float, float]:
    """(how much the fire is cooled 0..1, overall height scale) from the recent ingredients."""
    weights = (1.0, 0.6, 0.35, 0.2, 0.1)
    cooled = max((ing.coals * w for ing, w in zip(state, weights)), default=0.0)
    return cooled, 1.0 - 0.6 * cooled


def render(state: list[str], theme: Theme, *, private_sparks: int = 0,
           tended_by: str = "", ago: str = "") -> str:
    """The fire for `state` (ingredient keys, newest first) in one theme."""
    ings = [INGREDIENTS[k] for k in state[:POT_SIZE]]
    cooled, scale = _look(ings)
    dominant = next((i for i in ings if i.coals == 0), None)
    glow_colour = dominant.flame[1] if dominant else "#F0B04A"
    dark = theme.name == "dark"
    rune_colour = glow_colour if dark else (dominant.flame[0] if dominant else "#B5731F")
    rng = random.Random(7)

    stone, stone_hi = ("#4C566A", "#657089") if dark else ("#9AA5B8", "#B8C2D3")
    bark, bark_end = ("#5B4636", "#8A6A4E") if dark else ("#7A5A43", "#A88060")

    defs = [
        f'<radialGradient id="ground" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{glow_colour}" '
        f'stop-opacity="{.42 * (1 - .6 * cooled):.2f}"/><stop offset="1" stop-color="{glow_colour}" stop-opacity="0"/></radialGradient>',
        f'<radialGradient id="air" cx="0.5" cy="0.62" r="0.5"><stop offset="0" stop-color="{glow_colour}" '
        f'stop-opacity="{.16 * (1 - .7 * cooled):.2f}"/><stop offset="1" stop-color="{glow_colour}" stop-opacity="0"/></radialGradient>',
        '<radialGradient id="coal" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#FF8A3D"/>'
        '<stop offset="1" stop-color="#FF5A1F" stop-opacity="0"/></radialGradient>',
        f'<linearGradient id="aurora" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#88C0D0"/>'
        f'<stop offset=".5" stop-color="#A3BE8C"/><stop offset="1" stop-color="#BF616A"/></linearGradient>',
        f'<clipPath id="card"><rect width="{W}" height="{H}" rx="12"/></clipPath>',
    ]

    parts: list[str] = []
    # --- sky: stars, a pale moon, far pines, rolling hills
    parts.append(f'<rect width="{W}" height="{H}" fill="{theme.bg}"/>')
    parts.append(f'<circle cx="{FIRE_X}" cy="215" r="250" fill="url(#air)"/>')
    star_colour = "#E5E9F0" if dark else "#4C566A"
    for _ in range(46):
        x, y = rng.uniform(20, W - 20), rng.uniform(70, 230)
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rng.choice((.7, .9, 1.2)):.1f}" '
                     f'fill="{star_colour}" opacity="{rng.uniform(.25, .75) if dark else rng.uniform(.12, .3):.2f}"/>')
    parts.append(f'<circle cx="778" cy="92" r="20" fill="{"#E5E9F0" if dark else "#D8DEE9"}" opacity="{.9 if dark else .8}"/>')
    parts.append(f'<circle cx="788" cy="86" r="18" fill="{theme.bg}"/>' if dark else
                 f'<circle cx="788" cy="86" r="18" fill="{theme.bg}"/>')
    for k in range(13):                                    # far pines along the hill line
        px = 20 + k * 72 + rng.uniform(-18, 18)
        ph = rng.uniform(34, 72)
        parts.append(
            f'<path d="M{px - ph * .3:.1f} {HORIZON_Y - 26}L{px:.1f} {HORIZON_Y - 26 - ph:.1f}L{px + ph * .3:.1f} {HORIZON_Y - 26}Z" '
            f'fill="{theme.panel}" opacity=".9"/>')
    parts.append(f'<path d="M0 {HORIZON_Y}L0 {HORIZON_Y - 36}C150 {HORIZON_Y - 52} 330 {HORIZON_Y - 26} 520 {HORIZON_Y - 34}'
                 f'S790 {HORIZON_Y - 48} {W} {HORIZON_Y - 30}L{W} {HORIZON_Y}Z" fill="{theme.panel}" opacity=".7"/>')
    parts.append(f'<path d="M0 {HORIZON_Y}L0 {HORIZON_Y - 14}C220 {HORIZON_Y - 4} 400 {HORIZON_Y - 16} 580 {HORIZON_Y - 12}'
                 f'S820 {HORIZON_Y - 6} {W} {HORIZON_Y - 16}L{W} {HORIZON_Y}Z" fill="{theme.panel}" opacity=".95"/>')
    parts.append(f'<ellipse cx="{FIRE_X}" cy="{BASE_Y + 8}" rx="270" ry="64" fill="url(#ground)"/>')

    # --- back row of standing stones (runes glow in the fire's colour)
    back = []
    for idx, a in enumerate((-76, -48, -18, 18, 48, 76)):
        x = FIRE_X + 232 * math.sin(math.radians(a))
        y = BASE_Y - 4 - 26 * math.cos(math.radians(a))
        w, h = rng.uniform(44, 58), rng.uniform(52, 76)
        sx, sy = x, y - h / 2 + 8
        back.append(f'<path d="{_blob(sx, sy, w / 2, h / 2, rng)}" fill="{stone}" stroke="{stone}" stroke-width="5" stroke-linejoin="round"/>'
                    f'<path d="{_blob(sx - 3, sy - h * .18, w * .28, h * .2, rng, 6)}" fill="{stone_hi}" opacity=".55"/>')
        if idx in (0, 2, 3, 5):
            rune = RUNES[(idx * 3 + 1) % len(RUNES)]
            lit = .35 + .6 * (1 - cooled)
            back.append(f'<g transform="translate({sx:.1f} {sy:.1f}) scale(.95)" fill="none" stroke="{rune_colour}" '
                        f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" opacity="{lit:.2f}">'
                        f'<path d="{rune}"/></g>')
    parts.extend(back)

    # --- coals, back log, flames, front logs
    coal_level = .35 + .65 * cooled
    for dx, dy, rx in ((-46, 4, 30), (-6, 6, 36), (38, 4, 30), (0, -2, 22)):
        parts.append(f'<ellipse cx="{FIRE_X + dx}" cy="{BASE_Y + dy}" rx="{rx}" ry="9" fill="url(#coal)" opacity="{coal_level:.2f}"/>')
    parts.append(f'<g transform="translate({FIRE_X + 6} {BASE_Y - 2}) rotate(14)"><rect x="-62" y="-7" width="124" height="14" rx="7" fill="{bark}"/>'
                 f'<ellipse cx="62" cy="0" rx="4" ry="7" fill="{bark_end}"/></g>')

    sparks_total = 7
    spark_colours: list[str] = []
    tongues: list[str] = []
    for i, ing in reversed(list(enumerate(ings))):        # draw the smallest, oldest flames first
        if i >= len(TONGUES):
            continue
        offset, rel, width = TONGUES[i]
        cx = FIRE_X + offset
        sparks_total += ing.sparks
        if ing.coals:                                     # water: a little steam instead of a flame
            for k, dx in enumerate((-8, 9)):
                tongues.append(f'<path class="steam" d="M{cx + dx:.1f} {BASE_Y - 4}C{cx + dx - 12:.1f} {BASE_Y - 34} {cx + dx + 12:.1f} '
                               f'{BASE_Y - 62} {cx + dx:.1f} {BASE_Y - 96}" stroke="{ing.flame[2]}" stroke-width="3.4" '
                               f'stroke-linecap="round" fill="none" opacity=".34" style="animation-delay:-{k * 1.4}s"/>')
            continue
        spark_colours.append(ing.flame[1])
        height = 160 * rel * ing.height * scale
        lean = rng.uniform(-7, 7)
        outer, mid, inner = ing.flame
        tid = f"t{i}"
        defs.append(f'<linearGradient id="{tid}o" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{outer}"/>'
                    f'<stop offset="1" stop-color="{mid}" stop-opacity=".9"/></linearGradient>')
        defs.append(f'<linearGradient id="{tid}m" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{mid}"/>'
                    f'<stop offset="1" stop-color="{inner}" stop-opacity=".9"/></linearGradient>')
        defs.append(f'<radialGradient id="{tid}h" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{mid}" stop-opacity=".34"/>'
                    f'<stop offset="1" stop-color="{mid}" stop-opacity="0"/></radialGradient>')
        halo_w = width * 3.4
        tongues.append(f'<g class="tongue" style="animation-duration:{2.2 * ing.calm + i * .35:.2f}s;animation-delay:-{i * .6:.1f}s">'
                       f'<ellipse cx="{cx:.1f}" cy="{BASE_Y - height * .45:.1f}" rx="{halo_w / 2:.1f}" ry="{height * .72:.1f}" fill="url(#{tid}h)"/>'
                       f'<path d="{_flame_path(cx, BASE_Y, width, height, lean)}" fill="url(#{tid}o)"/>'
                       f'<path d="{_flame_path(cx, BASE_Y, width * .62, height * .66, lean * .5)}" fill="url(#{tid}m)"/>'
                       f'<path d="{_flame_path(cx, BASE_Y, width * .3, height * .36, lean * .25)}" fill="{inner}" opacity=".95"/></g>')
    parts.extend(tongues)

    parts.append(f'<g transform="translate({FIRE_X - 8} {BASE_Y + 3}) rotate(-12)"><rect x="-60" y="-7" width="120" height="14" rx="7" fill="{bark}"/>'
                 f'<ellipse cx="-60" cy="0" rx="4" ry="7" fill="{bark_end}"/><path d="M-30 -4H30" stroke="{bark_end}" stroke-width="1" opacity=".35"/></g>')
    parts.append(f'<g transform="translate({FIRE_X + 10} {BASE_Y + 9}) rotate(5)"><rect x="-52" y="-6" width="104" height="12" rx="6" fill="{bark}"/>'
                 f'<ellipse cx="52" cy="0" rx="3.5" ry="6" fill="{bark_end}"/></g>')

    # --- rising embers (CSS) and cyan private-work sparks
    spark_palette = spark_colours or ["#F0B04A"]
    n_sparks = max(3, round(sparks_total * (1 - .75 * cooled)))
    for _ in range(n_sparks):
        x = FIRE_X + rng.gauss(0, 34)
        y = BASE_Y - rng.uniform(40, 175)
        parts.append(f'<circle class="spark" cx="{x:.1f}" cy="{y:.1f}" r="{rng.uniform(1.1, 2.2):.1f}" fill="{rng.choice(spark_palette)}" '
                     f'style="--dx:{rng.uniform(-26, 26):.0f}px;animation-delay:-{rng.uniform(0, 5):.1f}s;animation-duration:{rng.uniform(3.4, 6.2):.1f}s"/>')
    for _ in range(private_sparks):
        x = FIRE_X + rng.gauss(0, 70)
        y = BASE_Y - rng.uniform(70, 215)
        s = rng.uniform(1.3, 2.3)
        parts.append(f'<g class="spark" style="--dx:{rng.uniform(-18, 18):.0f}px;animation-delay:-{rng.uniform(0, 5):.1f}s;animation-duration:{rng.uniform(4.2, 7):.1f}s">'
                     f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{s * 2.6:.1f}" fill="{theme.firefly}" opacity=".22"/>'
                     f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{s:.1f}" fill="{theme.firefly}"/></g>')

    # --- front stones, drawn over the flames' base
    for a in (-58, -20, 22, 60):
        x = FIRE_X + 215 * math.sin(math.radians(a))
        y = BASE_Y + 9 + 12 * math.cos(math.radians(a))
        w, h = rng.uniform(46, 62), rng.uniform(24, 32)
        parts.append(f'<path d="{_blob(x, y, w / 2, h / 2, rng)}" fill="{stone}" stroke="{stone}" stroke-width="5" stroke-linejoin="round"/>'
                     f'<path d="{_blob(x - 4, y - h * .22, w * .3, h * .18, rng, 6)}" fill="{stone_hi}" opacity=".5"/>')

    # --- header, aurora line, footer
    status = _status(ings)
    tended = f" Last tended by @{esc(tended_by)}{', ' + esc(ago) if ago else ''}." if tended_by else ""
    parts.append(text(28, 33, "THE HEARTHFIRE", theme.text, 20, weight="bold"))
    parts.append(text(28, 58, "Toss an ingredient in from the jars below and watch the flames change.", theme.muted, 12))
    parts.append(f'<rect x="0" y="{HORIZON_Y}" width="{W}" height="2" fill="url(#aurora)" opacity=".7"/>')
    parts.append(f'<rect x="0" y="{HORIZON_Y + 2}" width="{W}" height="{H - HORIZON_Y - 2}" fill="{theme.panel}"/>')
    parts.append(text(28, HORIZON_Y + 38, status + tended, theme.text, 12))
    parts.append(text(28, HORIZON_Y + 62, f"The fire remembers the last {POT_SIZE} ingredients and burns low when nobody tends it."
                      + (" Cyan sparks are my private contributions." if private_sparks else ""), theme.muted, 10))
    parts.append(text(28, HORIZON_Y + 78, "Stones, runes and flames are drawn by code; nothing a visitor types is ever shown.", theme.muted, 10))

    style = (
        "@media (prefers-reduced-motion: no-preference){"
        ".tongue{transform-box:fill-box;transform-origin:50% 100%;animation:flick 2.4s ease-in-out infinite alternate}"
        ".spark{animation:rise 4.5s ease-out infinite}"
        ".steam{animation:drift 4s ease-in-out infinite alternate}}"
        "@keyframes flick{from{transform:skewX(-2.5deg) scaleY(.96)}to{transform:skewX(2.5deg) scaleY(1.05)}}"
        "@keyframes rise{0%{transform:translate(0,40px);opacity:0}15%{opacity:1}100%{transform:translate(var(--dx),-60px);opacity:0}}"
        "@keyframes drift{from{transform:translateX(-4px);opacity:.2}to{transform:translateX(5px);opacity:.42}}"
    )
    description = (f"A night clearing with a ring of standing stones and a campfire. {status}"
                   + (" Cyan sparks stand for private contributions." if private_sparks else ""))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
        f'aria-labelledby="t d" font-family="{FONT}"><title id="t">The Hearthfire</title><desc id="d">{esc(description)}</desc>'
        f'<style>{style}</style><defs>{"".join(defs)}</defs>'
        f'<g clip-path="url(#card)">{"".join(parts)}</g>'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="none" stroke="{theme.border}"/></svg>\n'
    )


def _status(ings: list[Ingredient]) -> str:
    """One plain sentence describing the fire."""
    if not ings:
        return "The fire is low. Add something to wake it."
    if ings[0].coals:
        return "The fire has been doused to glowing coals."
    words: list[str] = []
    for ing in ings:
        if ing.coals == 0 and ing.word not in words:
            words.append(ing.word)
    return "The fire burns " + (words[0] if len(words) == 1 else f"{words[0]} and {words[1]}") + "."
