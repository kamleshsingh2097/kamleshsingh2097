"""Tests for the fire rules: expiry, ranking, ties, spring water and state validation."""

import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from generators.brazier import rules

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
SAMPLE = Path(rules.__file__).with_name("state.sample.json")


def offer(ingredient, hours_ago, issue):
    return rules.Offering(ingredient, "octocat", NOW - timedelta(hours=hours_ago), issue)


def offers(*ingredients):
    """Offerings one hour apart, in the order given (the last is the newest)."""
    return [offer(name, len(ingredients) - i, i + 1) for i, name in enumerate(ingredients)]


def fire(*ingredients):
    return rules.fire_from(offers(*ingredients), NOW)


class ExpiryTests(unittest.TestCase):
    def test_empty_state_is_cold(self):
        result = rules.fire_from([], NOW)
        self.assertEqual((result.status, result.strength, result.flames), ("cold", 0.0, ()))
        self.assertEqual(result.runes, (None,) * 6)

    def test_offerings_expire_at_exactly_three_days(self):
        result = rules.fire_from([offer("pinecone", 72, 1), offer("moonpetal", 100, 2)], NOW)
        self.assertEqual(result.status, "cold")
        self.assertEqual(result.runes, (None,) * 6)

    def test_offering_just_under_three_days_still_burns(self):
        result = rules.fire_from([offer("pinecone", 71.9, 1)], NOW)
        self.assertEqual(result.flames, ("pinecone",))

    def test_future_offerings_are_ignored(self):
        self.assertEqual(rules.fire_from([offer("pinecone", -1, 1)], NOW).status, "cold")


class MixingTests(unittest.TestCase):
    def test_one_ingredient(self):
        result = fire("copper-dust")
        self.assertEqual((result.status, result.strength), ("burning", 1.0))
        self.assertEqual(result.flames, ("copper-dust",))

    def test_most_added_comes_first(self):
        result = fire("copper-dust", "copper-dust", "moonpetal")
        self.assertEqual(result.flames, ("copper-dust", "moonpetal"))

    def test_more_than_three_keeps_the_top_three(self):
        result = fire("frostroot", "frostroot", "frostroot", "moonpetal", "moonpetal",
                      "pinecone", "silverleaf")
        self.assertEqual(result.flames, ("frostroot", "moonpetal", "silverleaf"))

    def test_ties_go_to_the_newest(self):
        result = fire("copper-dust", "moonpetal", "elderwood", "pinecone")
        self.assertEqual(result.flames, ("pinecone", "elderwood", "moonpetal"))

    def test_same_time_ties_go_to_the_higher_issue_number(self):
        result = rules.fire_from([offer("moonpetal", 1, 8), offer("pinecone", 1, 7)], NOW)
        self.assertEqual(result.flames, ("moonpetal", "pinecone"))

    def test_input_order_does_not_matter(self):
        items = offers("copper-dust", "moonpetal", "spring-water", "pinecone")
        self.assertEqual(rules.fire_from(items[::-1], NOW), rules.fire_from(items, NOW))

    def test_runes_are_the_last_six_oldest_first(self):
        names = ("copper-dust", "moonpetal", "pinecone", "silverleaf",
                 "frostroot", "dragon-scale", "elderwood")
        self.assertEqual(fire(*names).runes, names[1:])

    def test_unlit_runes_are_none(self):
        self.assertEqual(fire("moonpetal").runes, ("moonpetal",) + (None,) * 5)


class SpringWaterTests(unittest.TestCase):
    def test_spring_water_douses_everything_before_it(self):
        result = fire("copper-dust", "moonpetal", "spring-water")
        self.assertEqual((result.status, result.strength, result.flames), ("doused", 0.0, ()))
        self.assertEqual(result.runes[:3], ("copper-dust", "moonpetal", "spring-water"))

    def test_only_later_offerings_reignite(self):
        result = fire("copper-dust", "copper-dust", "spring-water", "frostroot")
        self.assertEqual((result.status, result.flames), ("burning", ("frostroot",)))

    def test_only_the_latest_spring_water_matters(self):
        result = fire("spring-water", "pinecone", "spring-water", "elderwood")
        self.assertEqual(result.flames, ("elderwood",))

    def test_expired_spring_water_is_cold(self):
        result = rules.fire_from([offer("spring-water", 80, 1)], NOW)
        self.assertEqual(result.status, "cold")


class StateFileTests(unittest.TestCase):
    def entry(self, **changes):
        base = {"ingredient": "moonpetal", "by": "octocat",
                "at": "2026-12-30T10:00:00Z", "issue": 1}
        return {**base, **changes}

    def test_sample_file_parses_and_burns(self):
        state = json.loads(SAMPLE.read_text(encoding="utf-8"))
        result = rules.fire_from(rules.parse_state(state), NOW)
        self.assertEqual(result.flames, ("dragon-scale", "silverleaf", "frostroot"))

    def test_bad_entries_are_rejected(self):
        bad = [{"ingredient": "gold"}, {"ingredient": []}, {"by": "<script>"}, {"by": None},
               {"at": "yesterday"}, {"at": 5}, {"issue": 0}, {"issue": "1"}, {"issue": True}]
        for changes in bad:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                rules.parse_state({"version": 1, "offerings": [self.entry(**changes)]})

    def test_repeated_issue_numbers_are_rejected(self):
        with self.assertRaises(ValueError):
            rules.parse_state({"version": 1, "offerings": [self.entry(), self.entry()]})

    def test_wrong_shape_is_rejected(self):
        for data in ([], {}, {"version": 2, "offerings": []}, {"version": 1, "offerings": {}},
                     {"version": 1, "offerings": ["moonpetal"]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                rules.parse_state(data)


if __name__ == "__main__":
    unittest.main()
