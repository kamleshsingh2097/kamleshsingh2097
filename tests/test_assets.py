"""Every local assets/ path that README.md references must exist on disk."""

import re
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
ATTRIBUTE = re.compile(r"""\b(?:src|srcset)\s*=\s*(["'])(.*?)\1""", re.DOTALL)
MARKDOWN = re.compile(r"\]\(\s*<?([^)\s>]+)")  # links and images


def asset_paths(text):
    refs = [match.group(1) for match in MARKDOWN.finditer(text)]
    for match in ATTRIBUTE.finditer(text):
        # srcset may list several "path descriptor" candidates
        refs += [c.split()[0] for c in match.group(2).split(",") if c.split()]
    paths = {unquote(re.split(r"[?#]", ref)[0]).removeprefix("./") for ref in refs}
    return sorted(path for path in paths if path.startswith("assets/"))


def exists_with_exact_case(path):
    """GitHub is case-sensitive; the default macOS and Windows disks are not."""
    current = ROOT
    for part in path.split("/"):
        if not current.is_dir() or part not in {p.name for p in current.iterdir()}:
            return False
        current /= part
    return current.is_file()


class ReadmeAssetTests(unittest.TestCase):
    def test_every_referenced_asset_exists(self):
        paths = asset_paths((ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertTrue(paths, "no assets/ references found in README.md")
        for path in paths:
            with self.subTest(path=path):
                self.assertTrue(exists_with_exact_case(path), f"missing: {path}")


if __name__ == "__main__":
    unittest.main()
