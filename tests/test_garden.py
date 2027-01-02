"""Tests for the commit tree. Run from the repo root: python -m unittest discover -s tests"""

import copy
import json
import re
import unittest
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone

from generators.garden import history as hist
from generators.garden import lsystem, tree
from generators.theme import DARK, LIGHT


class SeasonTests(unittest.TestCase):
    def test_december_belongs_to_next_years_winter(self):
        self.assertEqual(hist.season_for(date(2026, 12, 18)), (2027, "winter"))
        self.assertEqual(hist.season_for(date(2027, 1, 5)), (2027, "winter"))

    def test_season_boundaries(self):
        self.assertEqual(hist.season_for(date(2026, 2, 28)), (2026, "winter"))
        self.assertEqual(hist.season_for(date(2026, 3, 1)), (2026, "spring"))
        self.assertEqual(hist.season_for(date(2026, 6, 1)), (2026, "summer"))
        self.assertEqual(hist.season_for(date(2026, 9, 1)), (2026, "autumn"))
        self.assertEqual(hist.season_for(date(2026, 11, 30)), (2026, "autumn"))

    def test_windows_are_contiguous(self):
        for year in (2024, 2025):
            for i, season in enumerate(hist.SEASONS):
                following = hist.SEASONS[(i + 1) % 4]
                next_year = year + 1 if season == "autumn" else year
                self.assertEqual(hist.season_end(year, season), hist.season_start(next_year, following))


class FetchTests(unittest.TestCase):
    """collect_history against a fake GitHub that never touches the network."""

    def fake_graphql(self, query, variables):
        if "createdAt" in query and "contributionsCollection" not in query:
            return {"user": {"createdAt": "2025-06-10T08:00:00Z"}}
        return {"user": {"contributionsCollection": {
            "restrictedContributionsCount": 5,
            "commitContributionsByRepository": [
                {"repository": {"isPrivate": False}, "contributions": {"totalCount": 7}},
                {"repository": {"isPrivate": True}, "contributions": {"totalCount": 3}},
            ],
        }}}

    def test_counts_split_public_and_private(self):
        now = datetime(2026, 12, 18, tzinfo=timezone.utc)
        result = hist.collect_history("someone", now=now, graphql=self.fake_graphql, log=lambda *_: None)
        hist.validate_history(result)
        self.assertEqual(result["years"][0]["year"], 2025)
        self.assertEqual(result["years"][-1]["year"], 2027)   # in-progress winter
        summer_2025 = result["years"][0]["seasons"]["summer"]
        self.assertEqual(summer_2025, {"public": 7, "private": 8, "repos": 1})
        # seasons before the account existed stay empty
        self.assertEqual(result["years"][0]["seasons"]["winter"]["public"], 0)

    def test_no_repository_names_are_stored(self):
        now = datetime(2026, 12, 18, tzinfo=timezone.utc)
        result = hist.collect_history("someone", now=now, graphql=self.fake_graphql, log=lambda *_: None)
        blob = json.dumps(result)
        self.assertNotIn("nameWithOwner", blob)
        self.assertNotIn("/", blob.replace("source", ""))   # no owner/repo strings

    def test_query_never_asks_for_repository_names(self):
        self.assertNotIn("nameWithOwner", hist.QUERY)
        self.assertNotIn("name ", hist.QUERY)

    def _window(self, public, private_repo, restricted, total):
        repos = []
        if public:
            repos.append({"repository": {"isPrivate": False}, "contributions": {"totalCount": public}})
        if private_repo:
            repos.append({"repository": {"isPrivate": True}, "contributions": {"totalCount": private_repo}})
        return {"user": {"contributionsCollection": {
            "restrictedContributionsCount": restricted, "totalCommitContributions": total,
            "commitContributionsByRepository": repos}}}

    def test_private_is_found_when_only_the_all_commits_total_shows_it(self):
        # token cannot see private repos and GitHub reports no restricted count,
        # but the all-commits total still includes the private work
        parsed, raw = hist._parse_window(self._window(public=7, private_repo=0, restricted=0, total=20)["user"])
        self.assertEqual(parsed["private"], 13)
        self.assertEqual(raw["total_commits"], 20)

    def test_private_is_found_when_only_restricted_count_shows_it(self):
        parsed, _ = hist._parse_window(self._window(public=7, private_repo=0, restricted=9, total=7)["user"])
        self.assertEqual(parsed["private"], 9)

    def test_private_is_not_double_counted(self):
        # private-repo commits are part of the all-commits total, so they must not add twice
        parsed, _ = hist._parse_window(self._window(public=7, private_repo=3, restricted=0, total=10)["user"])
        self.assertEqual(parsed["private"], 3)

    def test_each_active_season_is_logged_without_names(self):
        lines = []
        now = datetime(2026, 12, 18, tzinfo=timezone.utc)
        hist.collect_history("someone", now=now, graphql=self.fake_graphql, log=lines.append)
        self.assertTrue(lines)
        self.assertTrue(all("private=" in line for line in lines))
        self.assertFalse(any("/" in line for line in lines))

    def test_refuses_truncated_data(self):
        def many(query, variables):
            if "contributionsCollection" not in query:
                return {"user": {"createdAt": "2026-01-01T00:00:00Z"}}
            repos = [{"repository": {"isPrivate": False}, "contributions": {"totalCount": 1}}] * 100
            return {"user": {"contributionsCollection": {
                "restrictedContributionsCount": 0, "commitContributionsByRepository": repos}}}
        with self.assertRaises(RuntimeError):
            hist.collect_history("x", now=datetime(2026, 12, 18, tzinfo=timezone.utc), graphql=many, log=lambda *_: None)


class ValidationTests(unittest.TestCase):
    def test_rejects_bad_documents(self):
        good = hist.mock_history()
        hist.validate_history(good)
        bad = copy.deepcopy(good)
        bad["years"][1]["seasons"]["spring"]["public"] = -1
        with self.assertRaises(ValueError):
            hist.validate_history(bad)
        bad = copy.deepcopy(good)
        bad["years"].reverse()
        with self.assertRaises(ValueError):
            hist.validate_history(bad)


class LSystemTests(unittest.TestCase):
    def test_same_seed_gives_same_growth(self):
        import random
        program = lsystem.expand(5)
        a = lsystem.turtle(program, -90, random.Random(3))
        b = lsystem.turtle(program, -90, random.Random(3))
        self.assertEqual(a, b)

    def test_growth_has_wood_and_leaf_sites(self):
        import random
        segments, leaves = lsystem.turtle(lsystem.expand(5), -90, random.Random(1))
        self.assertGreater(len(segments), 20)
        self.assertGreater(len(leaves), 10)

    def test_more_iterations_grow_more(self):
        self.assertGreater(len(lsystem.expand(6)), len(lsystem.expand(4)))

    def test_growth_is_capped(self):
        import random
        with self.assertRaises(OverflowError):
            lsystem.turtle(lsystem.expand(14), -90, random.Random(1))


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.history = hist.mock_history()

    @staticmethod
    def size(svg):
        root = ET.fromstring(svg)
        return float(root.get("width")), float(root.get("height"))

    def test_svg_is_valid_xml_in_both_themes(self):
        for theme in (DARK, LIGHT):
            root = ET.fromstring(tree.render(self.history, theme))
            self.assertTrue(root.tag.endswith("svg"))

    def test_output_is_deterministic(self):
        self.assertEqual(tree.render(self.history, DARK), tree.render(self.history, DARK))

    def test_private_stars_use_mint_token_and_are_separate(self):
        for theme in (DARK, LIGHT):
            svg = tree.render(self.history, theme)
            mint = tree.TOKENS[theme.name]["mint"]
            self.assertIn(f'<g class="private" fill="{mint}">', svg)
            self.assertIn('<path class="ff"', svg)
            self.assertIn("private (count only)", svg)

    def test_private_only_season_gets_stars_but_no_leaves(self):
        history = {"login": "x", "through": "2026-12-18", "source": "t", "years": [
            {"year": 2026, "seasons": {
                "winter": {"public": 0, "private": 0, "repos": 0},
                "spring": {"public": 0, "private": 30, "repos": 0},
                "summer": {"public": 0, "private": 0, "repos": 0},
                "autumn": {"public": 0, "private": 0, "repos": 0}}}]}
        svg = tree.render(history, DARK)
        self.assertIn('class="private"', svg)
        self.assertNotIn('class="leaves"', svg)

    def test_empty_years_leave_knots(self):
        svg = tree.render(self.history, DARK)
        self.assertIn("2021 season-year: no contributions", svg)
        self.assertIn('class="quiet-year"', svg)

    def test_private_legend_only_when_there_is_private_activity(self):
        history = copy.deepcopy(self.history)
        for entry in history["years"]:
            for season in entry["seasons"].values():
                season["private"] = 0
        svg = tree.render(history, DARK)
        self.assertNotIn("private (count only)", svg)
        self.assertNotIn('class="private"', svg)
        self.assertIn("public contributions |", svg)
        self.assertNotIn("+ 0 private", svg)

    def test_limbs_sway_and_respect_reduced_motion(self):
        svg = tree.render(self.history, DARK)
        self.assertIn('class="limb"', svg)
        self.assertIn("@keyframes sway", svg)
        self.assertIn("prefers-reduced-motion:reduce", svg)
        self.assertIn("transform-origin:", svg)

    def test_every_active_year_has_a_limb(self):
        svg = tree.render(self.history, DARK)
        active = {e["year"] for e in self.history["years"]
                  if any(s["public"] or s["private"] for s in e["seasons"].values())}
        for year in active:
            self.assertIn(f'class="limb" data-year="{year}"', svg)

    def test_small_histories_still_get_visible_foliage(self):
        tiny = {"login": "x", "through": "2026-12-18", "source": "t", "years": [
            {"year": 2026, "seasons": {"winter": {"public": 0, "private": 0, "repos": 0},
                                       "spring": {"public": 1, "private": 0, "repos": 1},
                                       "summer": {"public": 0, "private": 0, "repos": 0},
                                       "autumn": {"public": 0, "private": 0, "repos": 0}}}]}
        svg = tree.render(tiny, DARK)
        self.assertGreater(svg.count("h0"), 5)                 # foliage dots are zero-length round strokes

    def test_everything_stays_inside_the_picture(self):
        svg = tree.render(self.history, DARK)
        width, height = self.size(svg)
        for match in re.finditer(r'<(?:ellipse|circle) cx="(-?[\d.]+)" cy="(-?[\d.]+)"', svg):
            x, y = float(match.group(1)), float(match.group(2))
            self.assertTrue(0 <= x <= width and 0 <= y <= height, (x, y))

    def test_no_repository_names_in_the_image(self):
        svg = tree.render(self.history, DARK)
        self.assertNotIn("nameWithOwner", svg)
        self.assertNotRegex(svg, r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+\.git")

    def test_meridian_astrolabe_chrome_and_typography(self):
        for theme in (DARK, LIGHT):
            svg = tree.render(self.history, theme)
            root = ET.fromstring(svg)
            texts = [el for el in root.iter() if el.tag.endswith("text")]
            self.assertTrue(texts)
            for el in texts:
                self.assertTrue(el.get("fill"))
                self.assertEqual(el.get("font-family"), tree.SERIF)
            self.assertIn(">Commit Garden<", svg)
            self.assertNotIn("COMMIT GARDEN", svg)
            self.assertNotIn("fireflies", svg)
            self.assertNotIn("#2E3440", svg)
            self.assertNotIn("#4DF3FF", svg)
            desc = next(el.text for el in root.iter() if el.tag.endswith("desc"))
            self.assertIn("Counts through", desc)
            self.assertIn("logarithmic scale", desc)

    def test_real_history_renders_at_full_detail(self):
        real = hist.load_history()
        summary = hist.summary(real)
        for theme in (DARK, LIGHT):
            full = tree._render(real, theme, hist.SEASONS, summary, 1.0)
            self.assertLess(len(full.encode("utf-8")), lsystem.MAX_BYTES)
            self.assertEqual(tree.render(real, theme), full)

    def test_stays_under_size_limit_even_for_huge_history(self):
        years = [{"year": y, "seasons": {s: {"public": 900, "private": 900, "repos": 5}
                                         for s in hist.SEASONS}} for y in range(2010, 2027)]
        big = {"login": "x", "through": "2026-12-18", "source": "stress", "years": years}
        self.assertLessEqual(len(tree.render(big, DARK).encode()), lsystem.MAX_BYTES)


if __name__ == "__main__":
    unittest.main()
