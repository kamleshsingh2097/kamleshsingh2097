"""Tests for the commit tree. Run from the repo root: python -m unittest discover -s tests"""

import copy
import json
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
        result = hist.collect_history("someone", now=now, graphql=self.fake_graphql)
        hist.validate_history(result)
        self.assertEqual(result["years"][0]["year"], 2025)
        self.assertEqual(result["years"][-1]["year"], 2027)   # in-progress winter
        summer_2025 = result["years"][0]["seasons"]["summer"]
        self.assertEqual(summer_2025, {"public": 7, "private": 8, "repos": 1})
        # seasons before the account existed stay empty
        self.assertEqual(result["years"][0]["seasons"]["winter"]["public"], 0)

    def test_no_repository_names_are_stored(self):
        now = datetime(2026, 12, 18, tzinfo=timezone.utc)
        result = hist.collect_history("someone", now=now, graphql=self.fake_graphql)
        blob = json.dumps(result)
        self.assertNotIn("nameWithOwner", blob)
        self.assertNotIn("/", blob.replace("source", ""))   # no owner/repo strings

    def test_query_never_asks_for_repository_names(self):
        self.assertNotIn("nameWithOwner", hist.QUERY)
        self.assertNotIn("name ", hist.QUERY)

    def test_refuses_truncated_data(self):
        def many(query, variables):
            if "contributionsCollection" not in query:
                return {"user": {"createdAt": "2026-01-01T00:00:00Z"}}
            repos = [{"repository": {"isPrivate": False}, "contributions": {"totalCount": 1}}] * 100
            return {"user": {"contributionsCollection": {
                "restrictedContributionsCount": 0, "commitContributionsByRepository": repos}}}
        with self.assertRaises(RuntimeError):
            hist.collect_history("x", now=datetime(2026, 12, 18, tzinfo=timezone.utc), graphql=many)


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
    def test_same_seed_gives_same_twig(self):
        a = lsystem.grow(4, (0, 0), 0, 10, seed=5)
        b = lsystem.grow(4, (0, 0), 0, 10, seed=5)
        self.assertEqual(a.segments, b.segments)
        self.assertEqual(a.tips, b.tips)

    def test_twig_has_wood_and_tips(self):
        twig = lsystem.grow(4, (0, 0), 0, 10, seed=1)
        self.assertTrue(twig.segments)
        self.assertTrue(twig.tips)


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.history = hist.mock_history()

    def test_svg_is_valid_xml_in_both_themes(self):
        for theme in (DARK, LIGHT):
            svg = tree.render(self.history, theme)
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))

    def test_output_is_deterministic(self):
        self.assertEqual(tree.render(self.history, DARK), tree.render(self.history, DARK))

    def test_private_fireflies_use_theme_colour_and_are_separate(self):
        svg = tree.render(self.history, DARK)
        self.assertIn('class="private"', svg)
        self.assertIn(DARK.firefly, svg)
        self.assertIn("private contributions (count only)", svg)

    def test_private_only_season_still_gets_fireflies_and_no_leaves(self):
        history = copy.deepcopy(self.history)
        for entry in history["years"]:
            for season in entry["seasons"].values():
                season["public"] = 0
        svg = tree.render(history, DARK)
        self.assertIn('class="private"', svg)
        self.assertNotIn('class="season"', svg)

    def test_empty_years_leave_knots(self):
        svg = tree.render(self.history, DARK)
        self.assertIn("2021: no contributions", svg)

    def test_stays_under_size_limit_even_for_huge_history(self):
        years = [{"year": y, "seasons": {s: {"public": 900, "private": 900, "repos": 5}
                                         for s in hist.SEASONS}} for y in range(2010, 2027)]
        big = {"login": "x", "through": "2026-12-18", "source": "stress", "years": years}
        self.assertLessEqual(len(tree.render(big, DARK).encode()), tree.MAX_BYTES)


if __name__ == "__main__":
    unittest.main()
