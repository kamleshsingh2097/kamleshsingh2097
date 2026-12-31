"""Tests for the name banner: the SVGs, the committed copies and the README wiring."""

import contextlib
import io
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from generators.brazier.ingredients import INGREDIENTS
from generators.brazier.rules import Fire
from generators.header import build

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "header"
SVG = "{http://www.w3.org/2000/svg}"
HEX = re.compile(r"#[0-9A-F]{6}")
DARK_RUNES = (None,) * 6
COLD = Fire("cold", 0.0, (), DARK_RUNES)
DOUSED = Fire("doused", 0.0, (), DARK_RUNES)
PHRASES = ["Software Engineering Intern", "FastAPI · Python · RAG",
           "Docker · Kubernetes · Cloud", "Shipping intelligence, one pipeline at a time."]
SUMMARY = ("Kamlesh Singh — Software Engineering Intern · FastAPI &amp; Python · RAG &amp; ML "
           "· DevOps &amp; Cloud")
BURNING = {key: Fire("burning", 1.0, (key,), DARK_RUNES)
           for key in INGREDIENTS if key != "spring-water"}
FIRES = (*BURNING.values(), DOUSED, COLD)


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two hex colours."""
    def luminance(colour: str) -> float:
        channels = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
        r, g, b_ = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_

    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


class RenderTests(unittest.TestCase):
    def test_every_state_and_theme_is_a_small_valid_svg_with_the_name(self):
        for palette in build.PALETTES:
            for fire in FIRES:
                with self.subTest(theme=palette.name, status=fire.status, flames=fire.flames):
                    svg = build.render(palette, fire)
                    root = ET.fromstring(svg)
                    self.assertEqual(root.get("viewBox"), "0 0 880 176")
                    self.assertEqual(root.get("aria-label"), "Kamlesh Singh")
                    self.assertEqual(root.find(f"{SVG}title").text, "Kamlesh Singh")
                    self.assertEqual([t.text for t in root.iter(f"{SVG}text")],
                                     [*build.NUMERALS, "Kamlesh Singh", *PHRASES])
                    self.assertLess(len(svg.encode()), 20 * 1024)

    def test_rotating_phrases_take_turns_over_16_seconds(self):
        for palette in build.PALETTES:
            root = ET.fromstring(build.render(palette, COLD))
            lines = [t for t in root.iter(f"{SVG}text") if t.text in PHRASES]
            self.assertEqual([line.get("opacity") for line in lines], ["1", "0", "0", "0"])
            self.assertEqual(len({(line.get("x"), line.get("y")) for line in lines}), 1)
            tracks = []
            for line in lines:
                animate = line.find(f"{SVG}animate")
                self.assertEqual(animate.get("attributeName"), "opacity")
                self.assertEqual(animate.get("dur"), "16s")
                self.assertEqual(animate.get("repeatCount"), "indefinite")
                times = [float(t) for t in animate.get("keyTimes").split(";")]
                values = [float(v) for v in animate.get("values").split(";")]
                self.assertEqual((times[0], times[-1], len(times)), (0, 1, len(values)))
                self.assertEqual(times, sorted(times))
                tracks.append(list(zip(times, values)))
            for step in range(1001):
                t = step / 1000
                shown = 0
                for track in tracks:
                    for (t0, v0), (t1, v1) in zip(track, track[1:]):
                        if t0 <= t <= t1:
                            shown += v0 + (v1 - v0) * (t - t0) / (t1 - t0) > 1e-9
                            break
                self.assertLessEqual(shown, 1, f"two phrases overlap at {t}")

    def test_doused_smoke_is_heavier_than_burning_smoke(self):
        for palette in build.PALETTES:
            for fire, width, colour in ((DOUSED, "2.2", palette.smoke),
                                        (BURNING["pinecone"], "1.3", palette.muted)):
                root = ET.fromstring(build.render(palette, fire))
                wisps = [p for p in root.iter(f"{SVG}path") if p.get("d") in build.SMOKE]
                self.assertEqual({(p.get("stroke-width"), p.get("stroke")) for p in wisps},
                                 {(width, colour)})

    def test_flame_dials_and_rule_take_the_accent(self):
        for palette in build.PALETTES:
            for fire in FIRES:
                with self.subTest(theme=palette.name, status=fire.status, flames=fire.flames):
                    colour = build.accent(palette, fire)
                    root = ET.fromstring(build.render(palette, fire))
                    glow = root.find(f".//{SVG}radialGradient")
                    self.assertEqual({stop.get("stop-color") for stop in glow}, {colour})
                    fire_gradient = root.find(f".//{SVG}linearGradient[@id='fire']")
                    self.assertEqual(fire_gradient[-1].get("stop-color"), colour)
                    body = root.find(f".//{SVG}path[@d='{build.FLAME}']")
                    self.assertEqual(body.get("fill"), "url(#fire)")
                    rule = root.find(f"{SVG}rect[@height='2']")
                    self.assertEqual(rule.get("fill"), colour)
                    dots = root.findall(f".//{SVG}circle[@r='3.5']")     # rim and astrolabe
                    self.assertEqual([d.get("fill") for d in dots], [colour, colour])
                    for radius in ("40", "56"):
                        arcs = [c for c in root.iter(f"{SVG}circle")
                                if c.get("r") == radius and c.get("stroke-dasharray")]
                        self.assertEqual([c.get("stroke") for c in arcs], [colour])
            self.assertEqual(build.accent(palette, DOUSED), palette.doused)
            self.assertEqual(build.accent(palette, COLD), palette.cold)

    def test_animation_follows_the_fire(self):
        fire = BURNING["pinecone"]
        for palette in build.PALETTES:
            for state, embers, smoke in ((fire, len(build.EMBERS), 2), (DOUSED, 0, 2), (COLD, 0, 0)):
                with self.subTest(theme=palette.name, status=state.status):
                    root = ET.fromstring(build.render(palette, state))
                    self.assertEqual(len(root.findall(f".//{SVG}circle[@r='1.3']")), embers)
                    wisps = [p for p in root.iter(f"{SVG}path") if p.get("d") in build.SMOKE]
                    self.assertEqual(len(wisps), smoke)
                    rim = [a for a in root.iter(f"{SVG}animateTransform")
                           if a.get("dur") == "12s"]
                    self.assertEqual(len(rim), 1)    # the rim dot always circles
                    flicker = [a for a in root.iter(f"{SVG}animate")
                               if a.get("attributeName") == "d"]
                    self.assertEqual(len(flicker), 2 if state.status == "burning" else 0)

    def test_every_ingredient_has_a_legible_accent_in_both_themes(self):
        for palette in build.PALETTES:
            accents = build.ACCENTS[palette.name]
            self.assertEqual(set(accents), set(INGREDIENTS))
            for colour in (*accents.values(), palette.doused, palette.cold):
                for backdrop in (palette.top, palette.bottom):
                    with self.subTest(theme=palette.name, colour=colour, backdrop=backdrop):
                        self.assertGreaterEqual(contrast(colour, backdrop), 3)

    def test_shapes_carry_their_own_hex_colours(self):
        for palette in build.PALETTES:
            root = ET.fromstring(build.render(palette, COLD))
            shapes = [e for e in root.iter() if e.tag in (f"{SVG}path", f"{SVG}circle", f"{SVG}rect")]
            self.assertTrue(shapes)
            for shape in shapes:
                fill = shape.get("fill", "")
                if fill == "none":
                    self.assertRegex(shape.get("stroke", ""), HEX)
                elif fill not in ("url(#bg)", "url(#glow)", "url(#fire)"):    # the gradients
                    self.assertRegex(fill, HEX)

    def test_no_styles_scripts_links_or_fitted_text(self):
        for palette in build.PALETTES:
            svg = build.render(palette, COLD)
            for banned in ("<script", "<style", "var(", "href=", "<image", "<foreignObject",
                           "https://", "textLength", "lengthAdjust"):
                self.assertNotIn(banned, svg)

    def test_build_writes_both_files_under_the_given_root(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = build.build(Path(folder), DOUSED)
            out = Path(folder) / "assets" / "header"
            self.assertEqual(paths, [out / "header-dark.svg", out / "header-light.svg"])
            for path, palette in zip(paths, build.PALETTES):
                self.assertEqual(path.read_text(encoding="utf-8"), build.render(palette, DOUSED))

    def test_command_without_a_state_file_draws_a_cold_hearth(self):
        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()):
                build.main(["--root", folder])
            path = Path(folder) / "assets" / "header" / "header-dark.svg"
            self.assertEqual(path.read_text(encoding="utf-8"), build.render(build.DARK, COLD))


class CommittedTests(unittest.TestCase):
    def test_committed_banners_match_the_generator_for_some_hearth_state(self):
        # the fire changes over time, so any state's picture is valid
        for palette in build.PALETTES:
            path = ASSETS / f"header-{palette.name}.svg"
            self.assertIn(path.read_text(encoding="utf-8"),
                          {build.render(palette, fire) for fire in FIRES})

    def test_readme_switches_banner_with_the_theme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        heading = re.search(r'<h1 align="center">(.*?)</h1>', readme, re.DOTALL)
        self.assertIsNotNone(heading)
        for theme in ("dark", "light"):
            self.assertIn(f'<source media="(prefers-color-scheme: {theme})" '
                          f'srcset="assets/header/header-{theme}.svg">', heading[1])
        self.assertIn(f'<img alt="{SUMMARY}" src="assets/header/header-light.svg" width="100%">',
                      heading[1])
        self.assertIn("This dial burns the same flame as the hearth below", readme)
        self.assertNotIn("Software Engineering Intern &nbsp;", readme)    # the old role line


if __name__ == "__main__":
    unittest.main()
