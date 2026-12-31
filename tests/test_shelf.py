"""Tests for the Relic Shelf: the committed tiles and their README wiring."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELICS = ROOT / "assets" / "relics"
NAMES = ("rag", "rust", "tickets", "cicd", "k8s")  # left to right
SIZE = (272, 662)
MAX_BYTES = 1024 * 1024
LINKED_TILE = re.compile(
    r'<a href="(https://[^"]+)"><img src="assets/relics/(\w+)\.webp" '
    r'width="20%" alt="([^"]+)"></a>'
)


class TileTests(unittest.TestCase):
    def test_every_tile_is_a_small_animated_webp_of_the_same_size(self):
        for name in NAMES:
            with self.subTest(name=name):
                data = (RELICS / f"{name}.webp").read_bytes()
                self.assertEqual((data[:4], data[8:16]), (b"RIFF", b"WEBPVP8X"))
                self.assertIn(b"ANIM", data[:64])
                size = tuple(int.from_bytes(data[i:i + 3], "little") + 1 for i in (24, 27))
                self.assertEqual(size, SIZE)
                self.assertLessEqual(len(data), MAX_BYTES)


class ReadmeTests(unittest.TestCase):
    def setUp(self):
        self.readme = (ROOT / "README.md").read_text(encoding="utf-8")

    def test_tiles_are_linked_and_described_in_shelf_order(self):
        tiles = LINKED_TILE.findall(self.readme)
        self.assertEqual([name for _, name, _ in tiles], list(NAMES))

    def test_tiles_touch_so_the_shelf_has_no_gaps(self):
        row = "".join(match.group(0) for match in LINKED_TILE.finditer(self.readme))
        self.assertIn(row, self.readme)


if __name__ == "__main__":
    unittest.main()
