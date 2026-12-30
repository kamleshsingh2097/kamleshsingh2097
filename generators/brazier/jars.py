"""One ingredient jar as a small standalone SVG (each jar is its own clickable image in the README)."""

from __future__ import annotations

from ..theme import Theme, esc, text
from .ingredients import Ingredient

JAR_W, JAR_H = 104, 150


def jar_svg(ingredient: Ingredient, theme: Theme) -> str:
    outer, mid, inner = ingredient.flame
    cx = JAR_W / 2
    liquid_top = 70
    body = (f"M{cx - 24} 52 L{cx - 24} 58 C{cx - 34} 64 {cx - 34} 72 {cx - 34} 80 "
            f"L{cx - 34} 106 C{cx - 34} 116 {cx - 26} 120 {cx - 18} 120 L{cx + 18} 120 "
            f"C{cx + 26} 120 {cx + 34} 116 {cx + 34} 106 L{cx + 34} 80 C{cx + 34} 72 {cx + 34} 64 {cx + 24} 58 "
            f"L{cx + 24} 52 Z")
    sparkles = "".join(
        f'<circle cx="{cx + dx}" cy="{y}" r="{r}" fill="{inner}" opacity="{o}"/>'
        for dx, y, r, o in ((-12, 100, 1.6, .9), (8, 92, 1.2, .8), (14, 108, 1.8, .7), (-4, 84, 1.1, .8)))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{JAR_W}" height="{JAR_H}" '
        f'viewBox="0 0 {JAR_W} {JAR_H}" role="img" aria-label="Add {esc(ingredient.label)} to the fire">'
        f'<title>Add {esc(ingredient.label)}: {esc(ingredient.effect)}</title>'
        f'<defs><linearGradient id="liq" x1="0" y1="1" x2="0" y2="0">'
        f'<stop offset="0" stop-color="{outer}"/><stop offset="1" stop-color="{mid}"/></linearGradient>'
        f'<radialGradient id="aura" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{mid}" stop-opacity=".45"/>'
        f'<stop offset="1" stop-color="{mid}" stop-opacity="0"/></radialGradient>'
        f'<clipPath id="glass"><path d="{body}"/></clipPath></defs>'
        f'<rect width="{JAR_W}" height="{JAR_H}" rx="10" fill="{theme.panel}"/>'
        f'<circle cx="{cx}" cy="92" r="46" fill="url(#aura)"/>'
        f'<g clip-path="url(#glass)"><rect x="0" y="{liquid_top}" width="{JAR_W}" height="60" fill="url(#liq)" opacity=".92"/>'
        f'<ellipse cx="{cx}" cy="{liquid_top}" rx="34" ry="3.2" fill="{inner}" opacity=".7"/>{sparkles}</g>'
        f'<path d="{body}" fill="none" stroke="{theme.muted}" stroke-width="1.6" opacity=".75"/>'
        f'<path d="M{cx - 27} 62 C{cx - 30} 72 {cx - 30} 86 {cx - 29} 100" fill="none" stroke="#fff" stroke-width="2" '
        f'stroke-linecap="round" opacity=".28"/>'
        f'<rect x="{cx - 17}" y="42" width="34" height="12" rx="3" fill="#8B6B4A"/>'
        f'<rect x="{cx - 17}" y="42" width="34" height="4" rx="2" fill="#A98558" opacity=".8"/>'
        + text(cx, 138, ingredient.label, theme.text, 11, anchor="middle", weight="bold")
        + text(cx, 22, "ADD", theme.muted, 9, anchor="middle", weight="bold")
        + "</svg>\n"
    )
