"""Build the 8 animated ingredient cards from the card video.

Writes only to <project>/cards-work/. Needs Pillow, plus ffmpeg on PATH or the imageio-ffmpeg package.
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[3]
VIDEO = ROOT / "assets" / "video_1.mp4"
OUT = ROOT / "cards-work"

NAMES = [
    "copper-dust", "moonpetal", "pinecone", "silverleaf",
    "frostroot", "dragon-scale", "elderwood", "spring-water",
]
# Crop boxes in video pixels (1280x736), read from the coordinate grid.
WIDTH, HEIGHT = 296, 278
LEFTS = [33, 339, 645, 951]
TOPS = [134, 421]
INSET, RADIUS = 1, 11  # rounded corners: trims the sheet's background

# Spring Water sparkles, in card pixels.
INNER_SPARKLE, INNER_RADIUS = (222, 188), 29
CORNER_BOX = (266, 236, WIDTH, HEIGHT)

FPS, QUALITY = 8, 68
# Only this window moves (card pixels); border and text stay on frame 0.
ART_BOX, ART_FEATHER = (28, 28, 268, 202), 4
# These two reach lower than the rest.
ART_BOXES = {
    "frostroot": (28, 28, 268, 206),
    "spring-water": (28, 28, 268, 206),
}


def find_ffmpeg():
    """ffmpeg from PATH, else the copy bundled with imageio-ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    return ffmpeg


def read_frames():
    """Every video frame, resampled to FPS."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [find_ffmpeg(), "-v", "error", "-i", str(VIDEO),
             "-vf", f"fps={FPS}", str(Path(tmp) / "%04d.png")],
            check=True,
        )
        return [Image.open(p).convert("RGB")
                for p in sorted(Path(tmp).glob("*.png"))]


def crop_card(frame, index):
    left, top = LEFTS[index % 4], TOPS[index // 4]
    card = frame.crop((left, top, left + WIDTH, top + HEIGHT))
    if NAMES[index] == "spring-water":
        patch_sparkles(card)
    return rounded(card)


def art_mask(name):
    mask = Image.new("L", (WIDTH, HEIGHT), 0)
    box = ART_BOXES.get(name, ART_BOX)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=14, fill=255)
    return mask.filter(ImageFilter.GaussianBlur(ART_FEATHER))


def save_animation(frames, name):
    """Save one forward-then-reverse loop; return its size and window view."""
    index = NAMES.index(name)
    cards = [crop_card(frame, index) for frame in frames]
    still, mask = cards[0], art_mask(name)
    cards = [Image.composite(card, still, mask) for card in cards]

    # Red tint marks the moving window, to check nothing is cut off.
    red = Image.new("RGBA", still.size, (255, 0, 0, 255))
    tint = mask.point(lambda v: v // 3)
    window = Image.composite(red, still, tint)

    loop = cards + cards[-2:0:-1]  # don't repeat either end frame
    path = OUT / f"{name}.webp"
    loop[0].save(
        path, save_all=True, append_images=loop[1:], loop=0,
        duration=round(1000 / FPS), quality=QUALITY, method=6,
    )

    # Read the file back: WebP may merge identical frames.
    with Image.open(path) as saved:
        total = 0
        for i in range(saved.n_frames):
            saved.seek(i)
            saved.load()
            total += saved.info["duration"]
        size = path.stat().st_size
        print(f"{path.name}: {size / 1024:.0f} KB, "
              f"{saved.width}x{saved.height}, {saved.n_frames} frames, "
              f"{total / 1000:.2f} s")
    return size, window


def patch_sparkles(card):
    """Cover both watermarks on Spring Water with mirrored card pixels."""
    mirrored = card.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # Inside the card: the same spot on the other side of the bottle.
    (x, y), r = INNER_SPARKLE, INNER_RADIUS
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).ellipse((x - r, y - r, x + r, y + r), fill=255)
    card.paste(mirrored, (0, 0), mask.filter(ImageFilter.GaussianBlur(3)))

    # Border: the mirrored bottom-left corner.
    corner = mirrored.crop(CORNER_BOX)
    mask = Image.new("L", corner.size, 0)
    ImageDraw.Draw(mask).rectangle((4, 4, mask.width, mask.height), fill=255)
    card.paste(corner, CORNER_BOX[:2], mask.filter(ImageFilter.GaussianBlur(2)))


def rounded(card):
    """Return the card with transparent, anti-aliased rounded corners."""
    scale = 4
    mask = Image.new("L", (WIDTH * scale, HEIGHT * scale), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (INSET * scale, INSET * scale,
         (WIDTH - INSET) * scale - 1, (HEIGHT - INSET) * scale - 1),
        radius=RADIUS * scale, fill=255,
    )
    out = card.convert("RGBA")
    out.putalpha(mask.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS))
    return out


def contact_sheet(cards):
    """All 8 cards on GitHub's dark (top) and light (bottom) backgrounds."""
    gap = 12
    w = 4 * WIDTH + 5 * gap
    h = 2 * HEIGHT + 3 * gap
    sheet = Image.new("RGB", (w, 2 * h), "#0d1117")
    ImageDraw.Draw(sheet).rectangle((0, h, w, 2 * h), fill="#ffffff")
    for band in (0, h):
        for i, card in enumerate(cards):
            x = gap + (i % 4) * (WIDTH + gap)
            y = band + gap + (i // 4) * (HEIGHT + gap)
            sheet.paste(card, (x, y), card)
    return sheet


def main():
    OUT.mkdir(exist_ok=True)
    frames = read_frames()
    if frames[0].size != (1280, 736):
        raise SystemExit(f"Unexpected video size: {frames[0].size}")

    cards = [crop_card(frames[0], i) for i in range(len(NAMES))]
    for name, card in zip(NAMES, cards):
        card.save(OUT / f"{name}.png", optimize=True)

    contact_sheet(cards).save(OUT / "contact-sheet.png")
    cards[-1].resize((WIDTH * 3, HEIGHT * 3), Image.Resampling.NEAREST).save(
        OUT / "spring-water-zoom.png")
    results = [save_animation(frames, name) for name in NAMES]
    contact_sheet([window for _, window in results]).save(
        OUT / "windows-sheet.png")
    print(f"Total: {sum(size for size, _ in results) / 1024:.0f} KB")
    print(f"Done. Open {OUT / 'windows-sheet.png'}")


if __name__ == "__main__":
    main()
