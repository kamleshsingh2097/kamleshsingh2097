"""Export one frame of the shelf video with a coordinate grid.

Usage (from anywhere):
    python still.py [--time 4.2]

Writes <project>/shelf-work/still-grid.jpg (outside the profile repo).
Needs ffmpeg on PATH and Pillow.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
VIDEO = ROOT / "assets" / "gemini_generated_video_6e137668.mp4"
OUT_DIR = ROOT / "shelf-work"


def extract_frame(time_s: float, dest: Path) -> None:
    if shutil.which("ffmpeg") is None:
        sys.exit("ffmpeg not found. Install it with: brew install ffmpeg")
    if not VIDEO.is_file():
        sys.exit(f"Video not found: {VIDEO}")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", str(time_s), "-i", str(VIDEO),
         "-frames:v", "1", str(dest)],
        check=True,
    )


def draw_grid(img: Image.Image) -> Image.Image:
    base = img.convert("RGBA")
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    font = ImageFont.load_default(size=13)
    width, height = base.size

    for x in range(0, width, 50):
        draw.line([(x, 0), (x, height)], fill=(255, 255, 255, 150 if x % 100 == 0 else 60))
    for y in range(0, height, 50):
        draw.line([(0, y), (width, y)], fill=(255, 255, 255, 150 if y % 100 == 0 else 60))

    for x in range(0, width, 100):
        draw.text((x + 3, 2), str(x), font=font, fill="yellow",
                  stroke_width=2, stroke_fill="black")
    for y in range(100, height, 100):
        draw.text((3, y + 2), str(y), font=font, fill="yellow",
                  stroke_width=2, stroke_fill="black")

    return Image.alpha_composite(base, layer).convert("RGB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--time", type=float, default=4.2, help="seconds into the video")
    args = parser.parse_args()

    OUT_DIR.mkdir(exist_ok=True)
    raw = OUT_DIR / "still.png"
    extract_frame(args.time, raw)
    out = OUT_DIR / "still-grid.jpg"
    with Image.open(raw) as img:
        draw_grid(img).save(out, quality=85)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
