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

    def test_tools_fit_within_right_bound_and_match_item_count(self):
        total_items = sum(len(g["items"]) for g in self.config["groups"])
        for theme in (DARK, LIGHT):
            root = ET.fromstring(toolbox.render(self.config, theme))
            fitted = [el for el in root.iter() if el.tag.endswith("text") and el.get("textLength")]
            self.assertEqual(len(fitted), total_items)
            for el in fitted:
                self.assertEqual(el.get("lengthAdjust"), "spacing")
                right = float(el.get("x")) + float(el.get("textLength"))
                self.assertLessEqual(right, toolbox.RIGHT + 0.1)

    def test_every_text_has_fill_and_font_family_and_light_avoids_low_contrast_line(self):
        for theme in (DARK, LIGHT):
            root = ET.fromstring(toolbox.render(self.config, theme))
            texts = [el for el in root.iter() if el.tag.endswith("text")]
            self.assertTrue(texts)
            for el in texts:
                self.assertTrue(el.get("fill"))
                self.assertTrue(el.get("font-family"))
                if theme is LIGHT:
                    self.assertNotEqual(el.get("fill").upper(), "#857A69")

    def test_plate_brackets_header_and_safety(self):
        for theme in (DARK, LIGHT):
            svg = toolbox.render(self.config, theme)
            root = ET.fromstring(svg)
            height = int(root.get("height"))
            self.assertEqual(height, 488)
            rect = next(el for el in root.iter() if el.tag.endswith("rect"))
            self.assertEqual(rect.get("x"), "10.5")
            self.assertEqual(rect.get("y"), "0.5")
            self.assertEqual(rect.get("width"), "879")
            self.assertEqual(rect.get("height"), str(height - 1))
            self.assertEqual(rect.get("rx"), "14")

            expected_brackets = (
                f"M24 34V15h19 M857 15h19v19 M24 {height - 26}v19h19 M857 {height - 7}h19v-19"
            )
            self.assertIn(f'd="{expected_brackets}"', svg)
            self.assertNotIn("badge requests", svg.lower())
            self.assertIn(f">{toolbox.esc(self.config['title'])}<", svg)
            self.assertIn(f">{toolbox.esc(self.config['subtitle'])}<", svg)

            body = svg.replace('xmlns="http://www.w3.org/2000/svg"', "")
            for banned in ("<script", "<foreignObject", "@font-face", "http://", "https://", "href="):
                self.assertNotIn(banned, body)
            urls = re.findall(r"url\(([^)]+)\)", svg)
            self.assertTrue(all(u == "#bg" for u in urls), urls)


    def test_long_group_wraps_and_grows_height_by_line(self):
        base_cfg = {"groups": [{"name": "Short", "items": ["Alpha", "Beta"]}]}
        long_cfg = {"groups": [{"name": "Short", "items": [f"ToolName{i:02d}" for i in range(10)]}]}
        base_root = ET.fromstring(toolbox.render(toolbox.validate(base_cfg), DARK))
        long_root = ET.fromstring(toolbox.render(toolbox.validate(long_cfg), DARK))

        base_h = int(base_root.get("height"))
        long_h = int(long_root.get("height"))
        self.assertEqual(long_h, base_h + toolbox.LINE)

        fitted = [el for el in long_root.iter() if el.tag.endswith("text") and el.get("textLength")]
        ys = sorted({float(el.get("y")) for el in fitted})
        self.assertEqual(len(ys), 2)
        second_line_xs = [float(el.get("x")) for el in fitted if float(el.get("y")) == ys[1]]
        self.assertEqual(min(second_line_xs), float(toolbox.TOOL_X))

    def test_roman_numerals_support_more_than_eight_groups(self):
        cfg = {"groups": [{"name": f"Group {i}", "items": ["Item"]} for i in range(1, 14)]}
        svg = toolbox.render(toolbox.validate(cfg), DARK)
        self.assertIn(">IX<", svg)
        self.assertIn(">XIII<", svg)

    def test_text_is_escaped(self):
        config = {"groups": [{"name": "A & B", "items": ["C<>", 'say "hi"']}]}
        svg = toolbox.render(toolbox.validate(config), LIGHT)
        ET.fromstring(svg)               # still well-formed
        self.assertIn("A &amp; B", svg)

    def test_rejects_bad_config(self):
        good = {"groups": [{"name": "A" * 18, "items": ["a"]}]}
        toolbox.validate(good)
        for bad in (
            {},
            {"groups": []},
            {"groups": [{"name": "", "items": ["a"]}]},
            {"groups": [{"name": "A" * 19, "items": ["a"]}]},
            {"groups": [{"name": "X", "items": []}]},
            {"groups": [{"name": "X", "items": ["a", "a"]}]},
            {"groups": [{"name": "X", "items": [1]}]},
            {"groups": [{"name": "X", "items": ["x" * 83]}]},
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
