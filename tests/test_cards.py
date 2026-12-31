"""Tests for the ingredient cards: the committed WebPs and their README wiring."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARDS = ROOT / "assets" / "cards"
NAMES = (  # README order, row by row
    "copper-dust", "moonpetal", "pinecone", "silverleaf",
    "frostroot", "dragon-scale", "elderwood", "spring-water",
)
SIZE = (296, 278)
MAX_BYTES = 160 * 1024
LINKED_CARD = re.compile(
    r'<a href="https://github\.com/kamleshsingh2097/kamleshsingh2097/issues/new'
    r'\?title=hearth%7C([\w-]+)&[^"]*">'
    r'<img src="assets/cards/([\w-]+)\.webp" width="100%" alt="([^"]+)"></a>'
)


class CardTests(unittest.TestCase):
    def test_every_card_is_a_small_looping_webp_of_the_same_size(self):
        for name in NAMES:
            with self.subTest(name=name):
                data = (CARDS / f"{name}.webp").read_bytes()
                self.assertEqual((data[:4], data[8:16]), (b"RIFF", b"WEBPVP8X"))
                size = tuple(int.from_bytes(data[i:i + 3], "little") + 1 for i in (24, 27))
                self.assertEqual(size, SIZE)
                anim = data.find(b"ANIM")
                self.assertNotEqual(anim, -1)
                loops = int.from_bytes(data[anim + 12:anim + 14], "little")
                self.assertEqual(loops, 0)  # 0 means forever
                self.assertIn(b"ANMF", data)
                self.assertLessEqual(len(data), MAX_BYTES)


class ReadmeTests(unittest.TestCase):
    def test_each_card_links_to_its_own_ingredient(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        cards = LINKED_CARD.findall(readme)
        self.assertEqual([image for _, image, _ in cards], list(NAMES))
        for ingredient, image, _ in cards:
            self.assertEqual(ingredient, image)


if __name__ == "__main__":
    unittest.main()
