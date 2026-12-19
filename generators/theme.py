"""Shared colours, light/dark themes and tiny SVG helpers for the profile generators.

The base palette is Nord (https://www.nordtheme.com), a public colour scheme.
Every generated image exists in a dark and a light variant so it reads well on
either GitHub theme.
"""

from __future__ import annotations

from dataclasses import dataclass
from xml.sax.saxutils import escape

FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str            # panel background
    border: str        # panel outline
    text: str          # titles
    muted: str         # secondary text
    ground: str        # soil mound under the tree
    bark: str          # trunk and limbs
    bark_light: str    # highlight stripe on the trunk
    knot: str          # knots left by years without activity
    firefly: str       # private-contribution fireflies
    seasons: dict      # season -> tuple of foliage colours


DARK = Theme(
    name="dark",
    bg="#2E3440",
    border="#3B4252",
    text="#ECEFF4",
    muted="#A7B1C2",
    ground="#3B4252",
    bark="#6E6259",
    bark_light="#948476",
    knot="#4F463F",
    firefly="#4DF3FF",
    seasons={
        "winter": ("#81A1C1", "#D8DEE9", "#9DB4D0"),
        "spring": ("#A3BE8C", "#C7DDA9", "#E9B8CF"),
        "summer": ("#7FAF6A", "#A3BE8C", "#5E9457"),
        "autumn": ("#D08770", "#EBCB8B", "#BF616A"),
    },
)

LIGHT = Theme(
    name="light",
    bg="#ECEFF4",
    border="#D8DEE9",
    text="#2E3440",
    muted="#4C566A",
    ground="#D8DEE9",
    bark="#6B5B50",
    bark_light="#8A776A",
    knot="#4A3F37",
    firefly="#0A8CA0",
    seasons={
        "winter": ("#6C7F94", "#8794A6", "#56677D"),
        "spring": ("#6B8F54", "#B8607F", "#86679A"),
        "summer": ("#4F7A43", "#668D4F", "#3B6B45"),
        "autumn": ("#B5573D", "#B08A2E", "#A34E5A"),
    },
)

THEMES = (DARK, LIGHT)


def esc(value: str) -> str:
    """Escape text for use inside SVG/XML content or attributes."""
    return escape(str(value), {'"': "&quot;"})


def text(x: float, y: float, content: str, fill: str, size: int = 12,
         anchor: str = "start", weight: str = "normal", halo: str | None = None,
         length: float | None = None) -> str:
    """One SVG <text> element using the shared monospace font stack.

    length: optional fixed text width; the glyphs are squeezed/stretched to fit, so layout
    does not depend on which monospace font the viewer has.
    halo: optional outline colour. It is drawn as a separate layer *under* the glyphs
    (not with paint-order, which some renderers ignore) so text stays readable over art.
    """
    fit = f' textLength="{length:.1f}" lengthAdjust="spacingAndGlyphs"' if length else ""

    def element(colour: str, extra: str = "") -> str:
        extra += fit
        return (
            f'<text x="{x:.1f}" y="{y:.1f}" fill="{colour}" font-size="{size}" '
            f'font-family="{FONT}" text-anchor="{anchor}" font-weight="{weight}"{extra}>'
            f"{esc(content)}</text>"
        )
    if not halo:
        return element(fill)
    return element(halo, f' stroke="{halo}" stroke-width="3.5" stroke-linejoin="round"') + element(fill)
