"""The hearth: a painted cold hearth with rune colours and light drawn as SVG, and a looping NumPy fire saved as animated WebP.

Usage (from the profile folder):
    python -m generators.brazier.render [state.json] [--now 2026-12-30T12:00:00Z] [--out hearth.webp]
"""
from __future__ import annotations
import argparse, base64, colorsys, io, json, math
from datetime import datetime, timezone
from pathlib import Path
HERE = Path(__file__).resolve().parent
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from .ingredients import INGREDIENTS as ING
from .rules import Fire, fire_from, parse_state

W, H = 1200, 675
BASE = Image.open(HERE / "base1200.png").convert("RGB")
_buf = io.BytesIO(); BASE.save(_buf, "JPEG", quality=86, optimize=True)
B64 = base64.b64encode(_buf.getvalue()).decode()

# (cx, cy, rx, ry) of a soft region that covers each standing stone, left to right
STONES = [(230, 490, 66, 130), (327, 440, 54, 95), (453, 433, 48, 70), (752, 431, 48, 70), (881, 436, 56, 95), (970, 488, 66, 130)]
PIT = (600, 548, 335, 108)
FLAME_BASE = (600, 530)
# (x1, y1, x2, y2, width) of each painted log, so it can be redrawn in front of the fire
LOGS = [(528, 536, 588, 500, 16), (573, 549, 611, 490, 19), (644, 550, 584, 493, 17), (662, 532, 608, 504, 14)]


# Seamless fire loop: FRAMES frames of FRAME_MS each. ROI (x0, y0, x1, y1) is the only area that moves.
FRAMES, FRAME_MS = 20, 70
ROI = (460, 170, 740, 560)


class Scene:
    """Collects SVG defs and drawing layers, and hands out unique ids."""

    def __init__(self):
        self.defs: list[str] = []
        self.layers: list[str] = []
        self._n = 0

    def uid(self, prefix: str) -> str:
        self._n += 1
        return f"{prefix}{self._n}"

    def add(self, *s: str) -> None:
        self.layers.extend(s)

    def define(self, *s: str) -> None:
        self.defs.extend(s)


def light_pool(sc: Scene, cx: float, cy: float, rx: float, ry: float, color: str, opacity: float) -> None:
    gid = sc.uid("pool")
    sc.define(f'<radialGradient id="{gid}" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{color}" stop-opacity="{opacity:.2f}"/>'
              f'<stop offset=".55" stop-color="{color}" stop-opacity="{opacity * .35:.2f}"/>'
              f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')
    sc.add(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="url(#{gid})"/>')


def hue_of(hex_: str) -> float:
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hsv(r, g, b)[0] * 360


def painted_orange_hue() -> float:
    """Average hue of the glowing orange runes in the painting, so we know how far to rotate."""
    hs = []
    for cx, cy in ((237, 473), (330, 427), (459, 413), (743, 423), (870, 430), (960, 480)):
        for x in range(cx - 14, cx + 15):
            for y in range(cy - 28, cy + 29):
                r, g, b = (c / 255 for c in BASE.getpixel((x, y)))
                h, s, v = colorsys.rgb_to_hsv(r, g, b)
                if s > .45 and v > .72:
                    hs.append(h * 360)
    return sum(hs) / len(hs)


LUMA = np.array([.3, .59, .11], np.float32)


def balanced_pair(key_a: str, key_b: str) -> list[np.ndarray]:
    """Both flame colours at the same perceived brightness, so neither ingredient drowns the other."""
    pair = [rgb(ING[k].flame[1]) for k in (key_a, key_b)]
    target = (pair[0] @ LUMA + pair[1] @ LUMA) / 2

    def fit(c: np.ndarray) -> np.ndarray:
        c = c * (target / (c @ LUMA))
        if c.max() > 1:   # too dark to reach the target by scaling alone: keep the hue, then lift toward white
            c = c / c.max()
            c = c + (1 - c) * np.clip((target - c @ LUMA) / (1 - c @ LUMA), 0, 1)
        return c

    return [fit(c) for c in pair]


def build(flame_keys: list[str], runes: list[str | None], status: str = "burning") -> str:
    """The still background plate. flame_keys: main, second, flicker (empty when not burning).
    runes: six ingredient keys (or None), left to right. status: "burning", "doused" or "cold"."""
    sc = Scene()
    base_hue = painted_orange_hue()
    R = f'filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"'
    ings = [ING[k] for k in flame_keys]
    sc.define(f'<image id="base" width="{W}" height="{H}" href="data:image/jpeg;base64,{B64}"/>',
              f'<filter id="glowb" {R}><feGaussianBlur stdDeviation="16"/></filter>', f'<filter id="soft" {R}><feGaussianBlur stdDeviation="3.2"/></filter>',
              '<radialGradient id="feather" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#fff"/><stop offset=".6" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>',
              f'<clipPath id="card"><rect width="{W}" height="{H}" rx="14"/></clipPath>')

    def tint(ing_key: str) -> tuple[float, float, float]:
        c = ING[ing_key].flame[1]
        r, g, b_ = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
        m = max(r, g, b_)
        return tuple(min(1.0, 1.25 * v / m) for v in (r, g, b_))

    def recolour(idx: int, region, ing_key: str | None, strength: float = 1.0, mode: str = "duo") -> None:
        cx, cy, rx, ry = region
        sc.define(f'<mask id="mk{idx}" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="#000"/>'
                  f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="url(#feather)" opacity="{strength}"/></mask>')
        glow_f = ""
        if ing_key is None:   # an empty slot: the stone sleeps and its rune goes dark
            f = ('<feColorMatrix type="saturate" values="0.12"/><feComponentTransfer><feFuncR type="linear" slope=".62"/>'
                 '<feFuncG type="linear" slope=".62"/><feFuncB type="linear" slope=".66"/></feComponentTransfer>')
        elif mode == "hue":
            deg = (hue_of(ING[ing_key].flame[1]) - base_hue) % 360
            f = f'<feColorMatrix type="hueRotate" values="{deg:.1f}"/><feColorMatrix type="saturate" values="1.15"/>'
        else:
            tr, tg, tb = tint(ing_key)
            m = (f'{.30 * tr:.3f} {.59 * tr:.3f} {.11 * tr:.3f} 0 0  {.30 * tg:.3f} {.59 * tg:.3f} {.11 * tg:.3f} 0 0  '
                 f'{.30 * tb:.3f} {.59 * tb:.3f} {.11 * tb:.3f} 0 0  0 0 0 1 0')
            f = f'<feColorMatrix type="matrix" values="{m}"/>'
            glow_f = (f'<filter id="hg{idx}" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">{f}'
                      '<feComponentTransfer><feFuncR type="linear" slope="3.2" intercept="-1.9"/><feFuncG type="linear" slope="3.2" intercept="-1.9"/>'
                      '<feFuncB type="linear" slope="3.2" intercept="-1.9"/></feComponentTransfer><feGaussianBlur stdDeviation="5"/></filter>')
        sc.define(f'<filter id="hf{idx}" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">{f}</filter>', glow_f)
        sc.add(f'<g mask="url(#mk{idx})"><g filter="url(#hf{idx})"><use href="#base"/></g></g>')
        if glow_f:
            sc.add(f'<g mask="url(#mk{idx})" opacity=".55"><g filter="url(#hg{idx})"><use href="#base"/></g></g>')

    sc.add('<use href="#base"/>')
    for i, (region, key) in enumerate(zip(STONES, runes)):
        recolour(i, region, key)
    if flame_keys:
        key_a, key_b = flame_keys[0], flame_keys[1 if len(flame_keys) > 1 else 0]
        glow_a, glow_b = ("#%02x%02x%02x" % tuple(int(v) for v in c * 255 + .5) for c in balanced_pair(key_a, key_b))
        recolour(9, PIT, key_a, .95, mode="hue")
        # the right half of the pit fades over to the second ingredient
        sc.define('<linearGradient id="lr" gradientUnits="userSpaceOnUse" x1="540" y1="0" x2="660" y2="0"><stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>',
                  f'<mask id="split" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="url(#lr)"/></mask>')
        sc.add('<g mask="url(#split)">')
        recolour(10, PIT, key_b, .95, mode="hue")
        sc.add('</g>')
        for colour, side in ((glow_a, -1), (glow_b, 1)):      # light spilling over the clearing, one colour per side
            light_pool(sc, 600 + 110 * side, 530, 250, 150, colour, .34)
            light_pool(sc, 600 + 45 * side, 430, 150, 190, colour, .2)
    elif status == "doused":      # wet coals: put out the painted orange glow (a cold hearth keeps its embers)
        recolour(9, PIT, None, .95)

    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="The hearth: a painted clearing with a living fire">'
            f'<defs>{"".join(sc.defs)}</defs><g clip-path="url(#card)">{"".join(sc.layers)}</g></svg>\n')


def rgb(hex_: str) -> np.ndarray:
    return np.array([int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


def lerp(a, b, w):
    return a + (b - a) * w


def smooth(lo: float, hi: float, v):
    s = np.clip((v - lo) / (hi - lo), 0, 1)
    return s * s * (3 - 2 * s)


def screen(a, b):
    return 1 - (1 - a) * (1 - b)


def noise(x, y, cell_x: float, cell_y: float, period: int, t: float, seed: int):
    """Value noise scrolling upward by exactly one vertical period while t goes 0 -> 1, so the loop has no seam."""
    grid = np.random.default_rng(seed).random((period, 64)).astype(np.float32)
    u, v = x / cell_x, y / cell_y + t * period
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = smooth(0, 1, u - iu), smooth(0, 1, v - iv)
    top = lerp(grid[iv % period, iu % 64], grid[iv % period, (iu + 1) % 64], fu)
    bottom = lerp(grid[(iv + 1) % period, iu % 64], grid[(iv + 1) % period, (iu + 1) % 64], fu)
    return lerp(top, bottom, fv)


def fire_frames(plate: Image.Image, flame_keys: list[str], private_sparks: int = 6) -> list[Image.Image]:
    """Composite, back to front: plate, smoke (normal alpha), fire and glow (screen), painted logs, front licks."""
    ings = [ING[k] for k in flame_keys]
    main = ings[0]
    second = ings[1] if len(ings) > 1 else main
    third = ings[2] if len(ings) > 2 else second
    pale = rgb(third.flame[1])
    c1, c2 = balanced_pair(flame_keys[0], flame_keys[1 if len(flame_keys) > 1 else 0])
    ink, ash = rgb("#07080C"), rgb("#8A9098")
    # per colour: deep edge, body, muted core, hot tip
    (d1, b1, k1, t1), (d2, b2, k2, t2) = [
        (lerp(c, ink, .6), lerp(c, ink, .22), lerp(lerp(c, ash, .25), pale, .15), lerp(c, pale, .25)) for c in (c1, c2)]

    x0, y0, x1, y1 = ROI
    bx, by = FLAME_BASE
    X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
    bg = np.asarray(plate.crop(ROI).convert("RGB"), np.float32) / 255
    mid = lerp(c1, c2, smooth(-34, 34, X - bx)[..., None])   # colour 1 on the left, colour 2 on the right

    mask = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(mask)
    for a, b, c, d, w in LOGS:
        draw.line((a, b, c, d), fill=255, width=w)
        for px, py in ((a, b), (c, d)):
            draw.ellipse((px - w / 2, py - w / 2, px + w / 2, py + w / 2), fill=255)
    logs = np.asarray(mask.crop(ROI).filter(ImageFilter.GaussianBlur(.7)), np.float32)[..., None] / 255
    # rim light: mostly the top edges of the logs, a little on the whole outline
    eroded = np.asarray(mask.crop(ROI).filter(ImageFilter.MinFilter(5)), np.float32)[..., None] / 255
    top_edge = np.clip(logs - np.roll(logs, 3, axis=0), 0, 1)
    rim = np.clip(.75 * top_edge + .35 * np.clip(logs - eroded, 0, 1), 0, 1)
    rim_img = Image.fromarray((rim[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
    rim_halo = np.asarray(rim_img, np.float32)[..., None] / 255
    # only the lower and outer ends of the logs stay solid in front; the tips and apex sink into the fire
    solid = np.clip(smooth(506, 542, Y) + .55 * smooth(30, 60, np.abs(X - bx)) * smooth(500, 524, Y), 0, 1)
    front_logs = logs * (.1 + .9 * solid)[..., None]
    middle = np.exp(-((Y - 520) / 24) ** 2)   # band across the middle of the logs
    hot = lerp(mid, pale, .25)

    rng = np.random.default_rng(9)
    colours = [c1] * 7 + [c2] * 7 + [rgb("#4DF3FF")] * private_sparks
    # start x, rise, drift, phase, rises per loop (whole number keeps the loop seamless), radius, colour
    embers = [(bx + rng.uniform(-48, 48), rng.uniform(80, 210), rng.uniform(-34, 34), rng.random(),
               int(rng.integers(1, 3)), rng.uniform(1.0, 1.9), c) for c in colours]

    def ribbons(xs, ys, t: float, seed: int):
        """0 = colour 1, 1 = colour 2: a hard-edged noise mask, biased so each colour favours its own side."""
        field = noise(xs, ys, 22, 46, 4, t, seed) + .18 * np.clip((xs - bx) / 55, -1, 1)
        return smooth(.45, .55, field)[..., None]

    up = by - Y
    h = up / (165 * main.height)
    frames = []
    for i in range(FRAMES):
        t = i / FRAMES
        # domain warp: bends the flame into curls, more strongly higher up
        wx = noise(X, Y, 34, 40, 4, t, 1) - .5
        wy = noise(X, Y, 30, 40, 4, t, 2) - .5
        lift = np.clip(h, 0, 1.2)
        Xd, Yd = X + wx * (18 + 58 * lift), Y + wy * 30
        turb = (.55 * noise(Xd, Yd, 30, 46, 4, t, 3) + .3 * noise(Xd, Yd, 15, 23, 8, t, 4)
                + .15 * noise(Xd, Yd, 8, 12, 16, t, 5))
        half = 68 * (1 - np.clip(h / 1.25, 0, 1)) ** .7 + 3
        r = np.abs(Xd - bx) / half
        heat = .9 * np.clip(1 - r, -1, 1) + .1 + (turb - .5) * (1.1 + 2.0 * lift) - .42 * lift
        heat *= smooth(-.1, .06, h) * (1 - smooth(.95, 1.3, h)) * (1 - smooth(1.1, 1.7, r))
        heat = np.clip(heat, 0, 1)
        alpha = smooth(.1, .46, heat)[..., None]

        w = ribbons(Xd, Yd, t, 6)
        col = lerp(lerp(d1, d2, w), lerp(b1, b2, w), smooth(.18, .48, heat)[..., None])
        col = lerp(col, lerp(k1, k2, w), smooth(.6, .95, heat)[..., None])
        fleck = smooth(.72, .9, noise(Xd, Yd, 9, 23, 8, t, 7)) * smooth(.35, .7, heat)
        col = lerp(col, pale, .4 * fleck[..., None])
        emit = col * alpha * .92

        bed = np.exp(-(((X - bx) / 46) ** 2 + ((Y - by + 6) / 13) ** 2))
        emit = screen(emit, mid * (.42 * bed)[..., None])
        for ex, rise, drift, phase, loops, radius, colour in embers:
            p = (t * loops + phase) % 1
            cx = ex + drift * p + 6 * math.sin(2 * math.pi * (p + phase))
            cy = by - 30 - rise * p
            dot = np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * radius ** 2))
            emit = screen(emit, colour * (dot * math.sin(math.pi * p))[..., None])
        blurred = Image.fromarray((np.clip(emit, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(14))
        glow = np.asarray(blurred, np.float32) / 255

        # dark smoke uses normal alpha, because screen could only brighten
        centre = bx + 20 * np.sin(up / 48 - 2 * math.pi * t)
        smoke = (.4 * smooth(70, 150, up) * (1 - smooth(240, 350, up))
                 * np.exp(-(((X - centre) / (20 + np.clip(up, 0, None) * .13)) ** 2))
                 * smooth(.3, .75, noise(X + wx * 40, Y, 24, 40, 4, t, 8)))[..., None]
        out = lerp(bg, lerp(mid, rgb("#14161D"), .75), smoke)
        out = screen(screen(out, emit), glow * .6)
        out = lerp(out, screen(bg * .78, glow * .22), front_logs)

        # burning wood: licking tongues over the logs, then glowing cracks and a hot ember rim on top
        Xf, Yf = X + wx * 34, Y + wy * 22
        hf = (by + 14 - Y) / (100 * main.height)
        lick = .6 * noise(Xf, Yf, 14, 30, 4, t, 9) + .4 * noise(Xf, Yf, 8, 15, 8, t, 10)
        rf = np.abs(Xf - bx) / (62 * (1 - np.clip(hf, 0, 1)) ** .55 + 5)
        front = .8 * np.clip(1 - rf, -1, 1) + .12 + (lick - .5) * 2.8 - .28 * np.clip(hf, 0, 1) + .22 * middle
        front *= smooth(-.05, .18, hf) * (1 - smooth(.8, 1.15, hf)) * (1 - smooth(1.0, 1.5, rf))
        front = np.clip(front, 0, 1)
        wf = ribbons(Xf, Yf, t, 11)
        fcol = lerp(lerp(b1, b2, wf), lerp(k1, k2, wf), smooth(.35, .75, front)[..., None])
        fcol = lerp(fcol, lerp(t1, t2, wf), .6 * smooth(.75, 1, front)[..., None])
        # 38% weaker over the wood, so the charred silhouettes show through the flames
        femit = fcol * smooth(.1, .5, front)[..., None] * (.94 - .16 * front_logs) * (1 - .38 * logs)
        fblur = Image.fromarray((np.clip(femit, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))
        out = screen(screen(out, femit), np.asarray(fblur, np.float32) / 255 * .5)

        flicker = (.55 + .45 * noise(X, Y, 14, 14, 8, t, 12))[..., None]
        cracks = smooth(.56, .8, noise(X, Y, 7, 9, 8, t, 13)) * (.35 + .65 * middle)
        out = screen(out, hot * logs * cracks[..., None] * .5)
        out = screen(out, hot * np.clip(rim * 1.1 + rim_halo * .9, 0, 1) * flicker * .8)

        # soft-clamp the brightest areas and restore their colour, so emerald and violet don't wash out to white
        lum = (out @ np.array([.3, .59, .11], np.float32))[..., None]
        capped = np.where(lum > .55, .55 + (lum - .55) * .5, lum)
        out = capped + (out * capped / np.maximum(lum, 1e-4) - capped) * (1 + .35 * smooth(.45, .75, lum))

        frame = plate.copy()
        frame.paste(Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8)), (x0, y0))
        frame.putalpha(plate.getchannel("A"))   # keep the rounded card corners
        frames.append(frame)
    return frames


def coal_frames(plate: Image.Image, status: str) -> list[Image.Image]:
    """The same seamless loop without flames. "doused": thick pale steam. "cold": breathing embers and thin smoke."""
    doused = status == "doused"
    x0, y0, x1, y1 = ROI
    bx, by = FLAME_BASE
    X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
    bg = np.asarray(plate.crop(ROI).convert("RGB"), np.float32) / 255
    warm = smooth(.15, .45, bg[..., 0] - bg[..., 2])[..., None]   # the painted glowing cracks and embers
    up = by - Y
    colour = rgb("#B9C4CF" if doused else "#6E737C")
    amount = .6 if doused else .3
    edge = 1 - smooth(90, 138, np.abs(X - bx))   # fade out before the sides of the moving area

    frames = []
    for i in range(FRAMES):
        t = i / FRAMES
        out = bg
        if not doused:
            flicker = noise(X, Y, 14, 14, 8, t, 12)[..., None]
            out = np.clip(bg * (1 + warm * (flicker - .5) * .7), 0, 1)
        wx = noise(X, Y, 34, 40, 4, t, 1) - .5
        centre = bx + 20 * np.sin(up / 48 - 2 * math.pi * t)
        steam = (amount * edge * smooth(-20, 40, up) * (1 - smooth(200, 340, up))
                 * np.exp(-(((X - centre) / (34 + np.clip(up, 0, None) * .16)) ** 2))
                 * smooth(.3, .75, noise(X + wx * 40, Y, 24, 40, 4, t, 8)))[..., None]
        out = lerp(out, colour, steam)

        frame = plate.copy()
        frame.paste(Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8)), (x0, y0))
        frame.putalpha(plate.getchannel("A"))
        frames.append(frame)
    return frames


def utc(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def render(fire: Fire, out: Path) -> None:
    """Draw `fire` and save it as an animated WebP at `out`."""
    import resvg_py
    flames = list(fire.flames)
    png = bytes(resvg_py.svg_to_bytes(svg_string=build(flames, list(fire.runes), fire.status), width=W))
    plate = Image.open(io.BytesIO(png)).convert("RGBA")
    frames = fire_frames(plate, flames) if fire.status == "burning" else coal_frames(plate, fire.status)
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(out, "WEBP", save_all=True, append_images=frames[1:], duration=FRAME_MS, loop=0,
                   quality=80, method=6, minimize_size=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Render the hearth from a state file.")
    cli.add_argument("state", nargs="?", type=Path,
                     default=HERE / "state.sample.json")
    cli.add_argument("--now", type=utc, default=None, help="UTC time such as 2026-12-30T12:00:00Z")
    cli.add_argument("--out", type=Path, default=HERE.parents[1] / "assets" / "hearth.webp")
    args = cli.parse_args()

    offerings = parse_state(json.loads(args.state.read_text(encoding="utf-8")))
    fire = fire_from(offerings, args.now or datetime.now(timezone.utc))
    render(fire, args.out)
    print(fire.status, list(fire.flames), args.out.name, args.out.stat().st_size // 1024, "KB")
