"""Tests for the toolbox graphic and the workflows."""

import copy
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

from generators.garden import history as hist
from generators.theme import DARK, LIGHT
from generators.toolbox import toolbox

ROOT = Path(__file__).resolve().parent.parent


class ToolboxTests(unittest.TestCase):
    def setUp(self):
        self.config = toolbox.load_config()

    def test_real_config_is_valid_and_renders_both_themes(self):
        for theme in (DARK, LIGHT):
            root = ET.fromstring(toolbox.render(self.config, theme))
            self.assertTrue(root.tag.endswith("svg"))

    def test_every_item_appears_in_the_svg(self):
        svg = toolbox.render(self.config, DARK)
        for group in self.config["groups"]:
            for item in group["items"]:
                self.assertIn(f">{toolbox.esc(item)}<", svg)

    def test_chips_never_leave_the_panel(self):
        svg = toolbox.render(self.config, DARK)
        for match in re.finditer(r'<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)" height="26"', svg):
            right = float(match.group(1)) + float(match.group(2))
            self.assertLessEqual(right, toolbox.W - toolbox.MARGIN + 0.1)

    def test_text_is_escaped(self):
        config = {"groups": [{"name": "A & B", "items": ["C<>", 'say "hi"']}]}
        svg = toolbox.render(toolbox.validate(config), LIGHT)
        ET.fromstring(svg)               # still well-formed
        self.assertIn("A &amp; B", svg)

    def test_rejects_bad_config(self):
        good = {"groups": [{"name": "X", "items": ["a"]}]}
        toolbox.validate(good)
        for bad in (
            {},
            {"groups": []},
            {"groups": [{"name": "", "items": ["a"]}]},
            {"groups": [{"name": "X", "items": []}]},
            {"groups": [{"name": "X", "items": ["a", "a"]}]},
            {"groups": [{"name": "X", "items": [1]}]},
        ):
            with self.assertRaises(ValueError):
                toolbox.validate(copy.deepcopy(bad))

    def test_no_unlearned_skills_listed(self):
        listed = {item.lower() for g in self.config["groups"] for item in g["items"]}
        for banned in ("terraform", "react", "typescript", "streamlit", "vite", "node.js"):
            self.assertNotIn(banned, listed)


class HistoryCacheTests(unittest.TestCase):
    def test_same_counts_ignores_through_date(self):
        a = hist.mock_history()
        b = copy.deepcopy(a)
        b["through"] = "2030-01-01"
        self.assertTrue(hist.same_counts(a, b))
        b["years"][2]["seasons"]["spring"]["public"] += 1
        self.assertFalse(hist.same_counts(a, b))


class WorkflowTests(unittest.TestCase):
    def load(self, name):
        data = yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text())
        data["triggers"] = data.get("on", data.get(True))     # YAML reads bare `on` as True
        return data

    def test_garden_runs_nightly_and_uses_a_secret(self):
        flow = self.load("garden.yml")
        self.assertIn("schedule", flow["triggers"])
        text = (ROOT / ".github" / "workflows" / "garden.yml").read_text()
        self.assertIn("secrets.GARDEN_TOKEN", text)
        self.assertNotRegex(text, r"ghp_[A-Za-z0-9]{20,}")     # no pasted token
        self.assertEqual(flow["permissions"], {"contents": "write"})

    def test_toolbox_only_fires_on_its_own_files(self):
        flow = self.load("toolbox.yml")
        paths = flow["triggers"]["push"]["paths"]
        self.assertTrue(all(not p.startswith("assets") for p in paths))   # no self-trigger loop

    def test_no_workflow_runs_on_pull_requests_with_secrets(self):
        for name in ("garden.yml", "toolbox.yml"):
            self.assertNotIn("pull_request", self.load(name)["triggers"])
            self.assertNotIn("pull_request_target", self.load(name)["triggers"])


if __name__ == "__main__":
    unittest.main()
