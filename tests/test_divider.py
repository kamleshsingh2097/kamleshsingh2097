"""Tests for the section dividers: the SVGs, the committed copies and the command."""

import contextlib
import io
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from generators.brazier.ingredients import INGREDIENTS
from generators.brazier.rules import Fire
from generators.divider import build

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "divider"
SVG = "{http://www.w3.org/2000/svg}"
HEX = re.compile(r"#[0-9A-F]{6}")
DARK_RUNES = (None,) * 6
COLD = Fire("cold", 0.0, (), DARK_RUNES)
DOUSED = Fire("doused", 0.0, (), DARK_RUNES)
BURNING = {key: Fire("burning", 1.0, (key,), DARK_RUNES)
           for key in INGREDIENTS if key != "spring-water"}
FIRES = (*BURNING.values(), DOUSED, COLD)


def every_picture():
    for phase in build.PHASES:
        for palette in build.PALETTES:
            for fire in FIRES:
                yield phase, palette, fire, build.render(palette, fire, phase=phase)


class RenderTests(unittest.TestCase):
    def test_every_state_and_theme_is_a_small_valid_svg(self):
        for phase, palette, fire, svg in every_picture():
            with self.subTest(phase=phase, theme=palette.name, status=fire.status, flames=fire.flames):
                root = ET.fromstring(svg)
                self.assertEqual(root.get("viewBox"), "0 0 900 84")
                self.assertLess(len(svg.encode()), 16 * 1024)

    def test_flame_arc_gear_diamonds_and_moons_take_the_accent(self):
        for phase, palette, fire, svg in every_picture():
            with self.subTest(phase=phase, theme=palette.name, status=fire.status, flames=fire.flames):
                colour = build.accent(palette, fire)
                root = ET.fromstring(svg)
                paths = list(root.iter(f"{SVG}path"))
                moon = build.MOON_PATHS[phase]
                fills = {d: [p.get("fill") for p in paths if p.get("d") == d]
                         for d in (build.DIAMOND, build.FLAME_RIGHT, build.BIG_GEAR, moon)}
                self.assertEqual(fills[build.DIAMOND], [colour, colour])
                self.assertEqual(fills[build.FLAME_RIGHT], [colour])
                self.assertEqual(fills[build.BIG_GEAR], [colour])
                self.assertEqual(fills[moon], [colour, colour])
                arc = root.find(f".//{SVG}circle[@r='20']")
                self.assertEqual(arc.get("stroke"), colour)

    def test_phases_are_distinct(self):
        dark = build.PALETTES[0]
        svgs = [build.render(dark, COLD, phase=p) for p in build.PHASES]
        self.assertEqual(len(set(svgs)), len(build.PHASES))

    def test_sparks_run_only_while_the_fire_burns(self):
        for phase, palette, fire, svg in every_picture():
            with self.subTest(phase=phase, theme=palette.name, status=fire.status):
                root = ET.fromstring(svg)
                sparks = root.findall(f".//{SVG}circle[@r='2.2']")
                self.assertEqual(len(sparks), 2 if fire.status == "burning" else 0)

    def test_gears_turn_in_every_state(self):
        for phase, palette, fire, svg in every_picture():
            with self.subTest(phase=phase, theme=palette.name, status=fire.status):
                turning = list(ET.fromstring(svg).iter(f"{SVG}animateTransform"))
                self.assertEqual(len(turning), 7)    # five gears, the arc and the needle

    def test_plain_inline_colours_and_nothing_else_embedded(self):
        for phase, palette, fire, svg in every_picture():
            for banned in ("<script", "<style", "var(", "href=", "<metadata", "c2pa", "https://"):
                self.assertNotIn(banned, svg)
            for shape in ET.fromstring(svg).iter():
                if shape.tag in (f"{SVG}path", f"{SVG}circle"):
                    for attribute in ("fill", "stroke"):
                        value = shape.get(attribute, "")
                        if value != "none":
                            self.assertRegex(value, HEX)

    def test_build_writes_all_phase_files_under_the_given_root(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = build.build(Path(folder), DOUSED)
            out = Path(folder) / "assets" / "divider"
            expected = [out / f"divider-{phase}-{palette.name}.svg"
                        for phase in build.PHASES for palette in build.PALETTES]
            self.assertEqual(paths, expected)
            for phase in build.PHASES:
                for palette in build.PALETTES:
                    path = out / f"divider-{phase}-{palette.name}.svg"
                    self.assertEqual(path.read_text(encoding="utf-8"),
                                     build.render(palette, DOUSED, phase=phase))

    def test_command_without_a_state_file_draws_a_cold_hearth(self):
        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()):
                build.main(["--root", folder])
            path = Path(folder) / "assets" / "divider" / "divider-1-dark.svg"
            dark = build.PALETTES[0]
            self.assertEqual(path.read_text(encoding="utf-8"), build.render(dark, COLD, phase=1))


class CommittedTests(unittest.TestCase):
    def test_committed_dividers_match_the_generator_for_some_hearth_state(self):
        # the fire changes over time, so any state's picture is valid
        for phase in build.PHASES:
            for palette in build.PALETTES:
                path = ASSETS / f"divider-{phase}-{palette.name}.svg"
                self.assertIn(path.read_text(encoding="utf-8"),
                              {build.render(palette, fire, phase=phase) for fire in FIRES})


if __name__ == "__main__":
    unittest.main()
