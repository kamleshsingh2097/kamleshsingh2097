"""Shared colours, light/dark themes and tiny SVG helpers for the profile generators.

The palette is Nord (https://www.nordtheme.com), a public colour scheme. The shape of
`Theme`, `svg_open` and `text` follows the helpers in Marie-Lynne Block's profile generator
(see NOTICE.md). Every generated image exists in a dark and a light variant so it reads well
on either GitHub theme.
"""

from __future__ import annotations

from dataclasses import dataclass
from xml.sax.saxutils import escape

# Polar Night
NORD0, NORD1, NORD2, NORD3 = "#2E3440", "#3B4252", "#434C5E", "#4C566A"
# Snow Storm
NORD4, NORD5, NORD6 = "#D8DEE9", "#E5E9F0", "#ECEFF4"
# Frost
NORD7, NORD8, NORD9, NORD10 = "#8FBCBB", "#88C0D0", "#81A1C1", "#5E81AC"
# Aurora
NORD11, NORD12, NORD13, NORD14, NORD15 = "#BF616A", "#D08770", "#EBCB8B", "#A3BE8C", "#B48EAD"

AURORA = [NORD14, NORD8, NORD9, NORD15, NORD11]

FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str          # page background
    panel: str       # raised surfaces: footer, hills, chips
    grid: str
    border: str
    text: str        # titles
    muted: str       # secondary text
    firefly: str     # private-contribution fireflies


DARK = Theme("dark", bg=NORD0, panel=NORD1, grid=NORD2, border=NORD1,
             text=NORD6, muted=NORD4, firefly="#4DF3FF")
LIGHT = Theme("light", bg=NORD6, panel=NORD5, grid=NORD4, border=NORD4,
              text=NORD0, muted=NORD3, firefly="#0A8CA0")
THEMES = (DARK, LIGHT)


def esc(value: str) -> str:
    """Escape text for use inside SVG/XML content or attributes."""
    return escape(str(value), {'"': "&quot;"})


def svg_open(width: int, height: int, theme: Theme, title: str, extra_attrs: str = "") -> str:
    """Opening <svg> tag, accessible title and the rounded background panel."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}" {extra_attrs}>'
        f"<title>{esc(title)}</title>"
        f'<rect width="{width}" height="{height}" rx="12" fill="{theme.bg}"/>'
    )


def text(x: float, y: float, content: str, fill: str, size: int = 12, anchor: str = "start",
         weight: str = "normal", opacity: float = 1.0, extra: str = "",
         length: float | None = None) -> str:
    """One SVG <text> element using the shared monospace font stack.

    length: optional fixed text width; the glyphs are squeezed/stretched to fit, so layout
    does not depend on which monospace font the viewer has.
    """
    fit = f' textLength="{length:.1f}" lengthAdjust="spacingAndGlyphs"' if length else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-family="{FONT}" font-size="{size}" '
        f'text-anchor="{anchor}" font-weight="{weight}" opacity="{opacity}"{fit} {extra}>'
        f"{esc(content)}</text>"
    )
