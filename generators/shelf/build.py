"""Cut the animated relic tiles from the shelf video.

Usage:
    python build.py [all|rag|rust|tickets|cicd|k8s]     (default: all)

Writes shelf-work/<name>.webp and <name>-frame.jpg (first frame, for review),
plus shelf-preview.jpg (all five side by side) when building all.
Needs ffmpeg on PATH and Pillow.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

from still import OUT_DIR, VIDEO

# All boxes are in 1280x720 video pixels.
TILE_W, TILE_TOP, TILE_BOTTOM = 218, 120, 650
TILE_LEFT = 94
PLAQUE_TOP, PLAQUE_BOTTOM = 577, 629
TILES = {  # name: (index, plaque left edge, title, tech line)
    "rag": (0, 115, "Agentic RAG", "FastAPI · FAISS · Ripgrep"),
    "rust": (1, 334, "RustDetector", "YOLO · ONNX · FastAPI"),
    "tickets": (2, 552, "Event Ticketing", "FastAPI · PostgreSQL"),
    "cicd": (3, 770, "AWS CI/CD", "Jenkins · Docker · ECR"),
    "k8s": (4, 988, "K8s & Grafana", "kubeadm · EKS · Loki"),
}

FPS = 12
FADE_FRAMES = 6   # 0.5 s loop crossfade
SCALE = 1.25      # output size relative to the video
QUALITY = 70

BOLD_FONTS = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]
PLAIN_FONTS = ["/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf"]


def load_font(candidates: list[str], size: int):
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def fitted_font(draw, text: str, candidates: list[str], size: int, max_width: float):
    font = load_font(candidates, size)
    while draw.textlength(text, font=font) > max_width and size > 8:
        size -= 1
        font = load_font(candidates, size)
    return font


def scaled(value: float) -> int:
    return round(value * SCALE)


def plaque_layer(first: Image.Image, plaque_left: int, tile_x: int, title: str, tech: str):
    """Clean plaque interior plus new text; the painted frame stays visible."""
    box = (
        scaled(plaque_left + 9 - tile_x), scaled(PLAQUE_TOP - TILE_TOP),
        scaled(plaque_left + 168 - tile_x), scaled(PLAQUE_BOTTOM - TILE_TOP),
    )
    # The median ignores the old lettering and keeps the plaque's own colour.
    colour = tuple(ImageStat.Stat(first.crop(box)).median[:3])

    mask = Image.new("L", first.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=scaled(5), fill=255)
    layer = Image.new("RGBA", first.size, colour + (0,))
    layer.putalpha(mask.filter(ImageFilter.GaussianBlur(1.2)))

    draw = ImageDraw.Draw(layer)
    centre = (box[0] + box[2]) / 2
    width = box[2] - box[0] - scaled(6)
    for text, fonts, size, y, fill in (
        (title, BOLD_FONTS, 19, 593, (236, 228, 214, 255)),
        (tech, PLAIN_FONTS, 13, 615, (206, 178, 138, 255)),
    ):
        font = fitted_font(draw, text, fonts, scaled(size), width)
        draw.text((centre, scaled(y - TILE_TOP)), text, font=font, fill=fill, anchor="mm")
    return layer


def remove_sparkle(frame: Image.Image, tile_x: int) -> Image.Image:
    """Cover the Gemini sparkle at the right end of the K8s plaque."""

    def box(left, top, right, bottom):
        return (scaled(left - tile_x), scaled(top - TILE_TOP),
                scaled(right - tile_x), scaled(bottom - TILE_TOP))

    def paste(patch, target):
        mask = Image.new("L", patch.size, 0)
        ImageDraw.Draw(mask).rectangle((2, 2, patch.width - 3, patch.height - 3), fill=255)
        frame.paste(patch, target[:2], mask.filter(ImageFilter.GaussianBlur(1.5)))

    frame = frame.copy()
    # Wall to the right of the plaque: borrow the same columns from 60 px higher.
    wall = box(1162, 568, 1192, 638)
    wall = (wall[0], wall[1], min(wall[2], frame.width), wall[3])
    rise = scaled(60)
    paste(frame.crop((wall[0], wall[1] - rise, wall[2], wall[3] - rise)), wall)
    # Right end of the plaque: mirror its clean left end.
    left_end = frame.crop(box(988, 568, 1014, 638))
    paste(left_end.transpose(Image.Transpose.FLIP_LEFT_RIGHT), box(1139, 568, 1165, 638))
    return frame


def read_frames(tile_x: int, folder: Path) -> list[Image.Image]:
    crop = f"crop={TILE_W}:{TILE_BOTTOM - TILE_TOP}:{tile_x}:{TILE_TOP}:exact=1"
    size = f"scale={scaled(TILE_W)}:{scaled(TILE_BOTTOM - TILE_TOP)}:flags=lanczos"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(VIDEO),
         "-vf", f"fps={FPS},format=rgb24,{crop},{size}", str(folder / "%04d.png")],
        check=True,
    )
    return [Image.open(p).convert("RGBA") for p in sorted(folder.glob("*.png"))]


def crossfade_loop(frames: list[Image.Image]) -> list[Image.Image]:
    """Blend the last frames into the first ones so the loop has no jump."""
    head, body, tail = frames[:FADE_FRAMES], frames[FADE_FRAMES:-FADE_FRAMES], frames[-FADE_FRAMES:]
    blended = [
        Image.blend(end, start, (i + 1) / (FADE_FRAMES + 1))
        for i, (start, end) in enumerate(zip(head, tail))
    ]
    return blended + body


def build_tile(name: str) -> Image.Image:
    index, plaque_left, title, tech = TILES[name]
    tile_x = TILE_LEFT + index * TILE_W

    with tempfile.TemporaryDirectory() as tmp:
        frames = crossfade_loop(read_frames(tile_x, Path(tmp)))
    if name == "k8s":
        frames = [remove_sparkle(f, tile_x) for f in frames]

    layer = plaque_layer(frames[0], plaque_left, tile_x, title, tech)
    frames = [Image.alpha_composite(f, layer).convert("RGB") for f in frames]

    out = OUT_DIR / f"{name}.webp"
    frames[0].save(out, save_all=True, append_images=frames[1:], loop=0,
                   duration=round(1000 / FPS), quality=QUALITY, method=6)
    frames[0].save(OUT_DIR / f"{name}-frame.jpg", quality=90)
    print(f"Wrote {out} ({out.stat().st_size / 1024:.0f} KB, {len(frames)} frames)")
    return frames[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", default="all", choices=["all", *TILES])
    choice = parser.parse_args().name

    OUT_DIR.mkdir(exist_ok=True)
    stills = [build_tile(name) for name in (TILES if choice == "all" else [choice])]

    if choice == "all":
        preview = Image.new("RGB", (sum(s.width for s in stills), stills[0].height))
        for i, still in enumerate(stills):
            preview.paste(still, (i * still.width, 0))
        preview.save(OUT_DIR / "shelf-preview.jpg", quality=90)
        print(f"Wrote {OUT_DIR / 'shelf-preview.jpg'}")


if __name__ == "__main__":
    main()
