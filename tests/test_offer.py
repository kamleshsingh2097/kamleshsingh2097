"""Tests for adding offerings: title matching, expiry, the daily limit and the owner exemption."""

import copy
import unittest
from datetime import datetime, timedelta, timezone

from generators.brazier.offer import add_offering
from generators.brazier.rules import parse_state

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
EMPTY = {"version": 1, "offerings": []}


def stamp(hours_ago):
    return (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def state_of(*hours_ago, user="octocat"):
    return {"version": 1, "offerings": [
        {"ingredient": "pinecone", "by": user, "at": stamp(h), "issue": i + 1}
        for i, h in enumerate(hours_ago)]}


def add(state, title="hearth|moonpetal", user="octocat", issue=99, hours_ago=0, owner=None):
    return add_offering(state, title, user, issue, stamp(hours_ago), NOW, owner)


class AddTests(unittest.TestCase):
    def test_adds_a_valid_offering_without_changing_the_input(self):
        state = state_of(1)
        before = copy.deepcopy(state)
        result = add(state)
        self.assertEqual((result.outcome, result.ingredient), ("added", "moonpetal"))
        self.assertEqual(result.state["offerings"][-1],
                         {"ingredient": "moonpetal", "by": "octocat", "at": stamp(0), "issue": 99})
        self.assertEqual(state, before)
        parse_state(result.state)

    def test_titles_are_matched_leniently(self):
        result = add(EMPTY, title="Hearth | Dragon Scale")
        self.assertEqual((result.outcome, result.ingredient), ("added", "dragon-scale"))

    def test_other_issues_are_ignored(self):
        for title in ("Bug report", "hearth moonpetal", "cauldron|moonpetal", ""):
            with self.subTest(title=title):
                self.assertEqual(add(EMPTY, title=title).outcome, "ignored")

    def test_anything_off_the_list_is_unknown(self):
        for name in ("", "gold", "moonpetal|extra", "moonpetal; rm -rf /",
                     "${{ secrets.GARDEN_TOKEN }}"):
            with self.subTest(name=name):
                result = add(EMPTY, title=f"hearth|{name}")
                self.assertEqual((result.outcome, result.state), ("unknown", EMPTY))

    def test_invalid_handles_never_reach_the_state(self):
        result = add(EMPTY, user="dependabot[bot]")
        self.assertEqual((result.outcome, result.state), ("bad-user", EMPTY))

    def test_same_issue_is_not_added_twice(self):
        first = add(EMPTY)
        again = add(first.state)
        self.assertEqual(again.outcome, "duplicate")
        self.assertEqual(again.state, first.state)

    def test_expired_offerings_are_removed_even_when_nothing_is_added(self):
        result = add(state_of(72, 71), title="Bug report")
        self.assertEqual([o["at"] for o in result.state["offerings"]], [stamp(71)])

    def test_an_issue_three_days_old_is_expired(self):
        result = add(EMPTY, hours_ago=72)
        self.assertEqual((result.outcome, result.state), ("expired", EMPTY))


class DailyLimitTests(unittest.TestCase):
    def test_third_offering_is_allowed(self):
        self.assertEqual(add(state_of(2, 1)).outcome, "added")

    def test_fourth_offering_is_refused(self):
        state = state_of(3, 2, 1)
        result = add(state)
        self.assertEqual((result.outcome, result.state), ("limit", state))

    def test_handles_are_compared_ignoring_case(self):
        self.assertEqual(add(state_of(3, 2, 1), user="OctoCat").outcome, "limit")

    def test_each_visitor_has_their_own_limit(self):
        self.assertEqual(add(state_of(3, 2, 1), user="hubot").outcome, "added")

    def test_an_offering_exactly_24_hours_old_no_longer_counts(self):
        self.assertEqual(add(state_of(24, 2, 1)).outcome, "added")
        self.assertEqual(add(state_of(23.9, 2, 1)).outcome, "limit")

    def test_window_is_measured_from_when_the_issue_was_opened(self):
        self.assertEqual(add(state_of(30, 29, 28), hours_ago=10).outcome, "limit")

    def test_owner_is_exempt(self):
        result = add(state_of(3, 2, 1, user="Owner-Name"), user="Owner-Name", owner="owner-name")
        self.assertEqual(result.outcome, "added")

    def test_owner_setting_does_not_exempt_others(self):
        self.assertEqual(add(state_of(3, 2, 1), owner="owner-name").outcome, "limit")


if __name__ == "__main__":
    unittest.main()
