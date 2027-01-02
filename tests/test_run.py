"""Tests for the workflow runner. No network: the GitHub API and the renderer are faked."""

import json
import tempfile
import unittest
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

from generators.brazier import run
from generators.brazier.rules import parse_state
from generators.divider import build as divider
from generators.header import build as header

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)


def issue(number, title="hearth|moonpetal", user="octocat", at="2026-12-30T11:00:00Z", **extra):
    return {"number": number, "title": title, "user": {"login": user}, "created_at": at, **extra}


class FakeRender:
    def __init__(self):
        self.fires = []

    def __call__(self, fire, out):
        self.fires.append(fire)
        out.write_bytes(b"webp")


class UpdateTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.assets = self.root / "assets"
        self.render = FakeRender()

    def update(self, *issues, now=NOW, owner=None):
        return run.update(self.root, list(issues), now, owner, self.render)

    def images(self):
        return sorted(p.name for p in self.assets.glob("hearth-*.webp"))

    def offerings(self):
        return json.loads((self.assets / "hearth-state.json").read_text(encoding="utf-8"))["offerings"]

    def test_first_run_without_issues_draws_a_cold_hearth(self):
        self.assertEqual(self.update(), [])
        self.assertEqual(self.offerings(), [])
        self.assertEqual(self.render.fires[0].status, "cold")
        self.assertEqual(len(self.images()), 1)

    def test_hearth_issues_are_added_and_others_left_alone(self):
        results = self.update(issue(1), issue(2, title="Bug report"), issue(3, title="hearth|gold"))
        self.assertEqual([(r["issue"], r["outcome"]) for r in results],
                         [(1, "added"), (3, "unknown")])
        self.assertEqual([o["issue"] for o in self.offerings()], [1])

    def test_daily_limit_applies_within_one_sweep_but_not_to_the_owner(self):
        issues = [issue(n) for n in range(1, 5)]
        self.assertEqual(self.update(*issues)[-1]["outcome"], "limit")
        (self.assets / "hearth-state.json").unlink()
        self.assertEqual(self.update(*issues, owner="octocat")[-1]["outcome"], "added")

    def test_a_new_fire_replaces_the_old_picture(self):
        (self.assets).mkdir()
        (self.assets / "other.svg").write_text("keep", encoding="utf-8")
        self.update()
        first = self.images()
        self.update(issue(1))
        self.assertEqual(len(self.images()), 1)
        self.assertNotEqual(self.images(), first)
        self.assertTrue((self.assets / "other.svg").exists())
        self.assertTrue((self.assets / "hearth-state.json").exists())

    def test_an_unchanged_fire_is_not_redrawn(self):
        self.update(issue(1))
        self.update()
        self.assertEqual(len(self.render.fires), 1)

    def test_expiry_updates_the_state_and_the_picture(self):
        self.update(issue(1))
        self.update(now=datetime(2027, 1, 3, tzinfo=timezone.utc))
        self.assertEqual(self.offerings(), [])
        self.assertEqual(self.render.fires[-1].status, "cold")

    def test_update_draws_the_banner_in_the_flame_colour(self):
        for number, title in ((1, "hearth|moonpetal"), (2, "hearth|spring-water")):
            self.update(issue(number, title=title, at=f"2026-12-30T11:0{number}:00Z"))
            for palette in header.PALETTES:
                banner = self.assets / "header" / f"header-{palette.name}.svg"
                self.assertEqual(banner.read_text(encoding="utf-8"),
                                 header.render(palette, self.render.fires[-1]))
        self.assertEqual(self.render.fires[-1].status, "doused")

    def test_update_draws_the_dividers_under_the_given_root(self):
        self.update(issue(1))
        for phase in divider.PHASES:
            for palette in divider.PALETTES:
                path = self.assets / "divider" / f"divider-{phase}-{palette.name}.svg"
                self.assertEqual(path.read_text(encoding="utf-8"),
                                 divider.render(palette, self.render.fires[-1], phase=phase))

    def test_update_writes_the_status_line(self):
        readme = self.root / "README.md"
        readme.write_text(f"{run.STATUS_START}old{run.STATUS_END}\n", encoding="utf-8")
        self.update(issue(1))
        text = readme.read_text(encoding="utf-8")
        self.assertIn("Latest: Moonpetal", text)
        self.assertNotIn("old", text)


class StatusLineTests(unittest.TestCase):
    def line(self, *entries):
        """Each entry is (ingredient, timestamp); issue numbers follow the order given."""
        offerings = [{"ingredient": name, "by": "octocat", "at": at, "issue": n}
                     for n, (name, at) in enumerate(entries, 1)]
        return run.status_line(parse_state({"version": 1, "offerings": offerings}), NOW)

    def test_burning_line(self):
        self.assertEqual(
            self.line(("copper-dust", "2026-12-30T11:00:00Z")),
            "<sub>🔥 Burning emerald &nbsp;·&nbsp; Latest: Copper Dust "
            "&nbsp;·&nbsp; 1 offering in the hearth</sub>")

    def test_latest_goes_by_time_then_issue(self):
        line = self.line(("dragon-scale", "2026-12-30T11:00:00Z"),
                         ("pinecone", "2026-12-30T10:00:00Z"))
        self.assertIn("Latest: Dragon Scale", line)
        self.assertIn("2 offerings", line)
        tied = self.line(("pinecone", "2026-12-30T11:00:00Z"),
                         ("elderwood", "2026-12-30T11:00:00Z"))
        self.assertIn("Latest: Elderwood", tied)

    def test_doused_line(self):
        line = self.line(("pinecone", "2026-12-30T10:00:00Z"),
                         ("spring-water", "2026-12-30T11:00:00Z"))
        self.assertIn("Doused", line)
        self.assertIn("Latest: Spring Water", line)
        self.assertNotIn("Burning", line)

    def test_doused_line_has_no_count(self):
        line = self.line(("pinecone", "2026-12-30T10:00:00Z"),
                         ("spring-water", "2026-12-30T11:00:00Z"))
        self.assertEqual(line, "<sub>♨️ Doused &nbsp;·&nbsp; Latest: Spring Water</sub>")

    def test_relit_line_counts_only_new_fuel(self):
        doused = (("pinecone", "2026-12-30T08:00:00Z"),
                  ("spring-water", "2026-12-30T09:00:00Z"))
        one = self.line(*doused, ("copper-dust", "2026-12-30T10:00:00Z"))
        self.assertIn("1 offering in the hearth", one)
        two = self.line(*doused, ("copper-dust", "2026-12-30T10:00:00Z"),
                        ("moonpetal", "2026-12-30T11:00:00Z"))
        self.assertIn("2 offerings in the hearth", two)

    def test_expired_offerings_leave_a_cold_line(self):
        cold = "<sub>🌑 Cold &nbsp;·&nbsp; Waiting for an offering</sub>"
        self.assertEqual(self.line(), cold)
        self.assertEqual(self.line(("pinecone", "2026-12-27T12:00:00Z")), cold)

    def test_no_visitor_name(self):
        self.assertNotIn("octocat", self.line(("pinecone", "2026-12-30T11:00:00Z")))


class ReadmeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.readme = Path(folder.name) / "README.md"

    def test_missing_readme_or_markers_is_not_an_error(self):
        self.assertFalse(run.link_image(self.readme, "hearth-abc.webp"))
        for text in ("# Hi\n", f"{run.START}\n", f"{run.END}\n{run.START}\n"):
            self.readme.write_bytes(text.encode())
            self.assertFalse(run.link_image(self.readme, "hearth-abc.webp"))
            self.assertEqual(self.readme.read_bytes(), text.encode())

    def test_status_needs_the_readme_and_both_markers_in_order(self):
        self.assertFalse(run.link_status(self.readme, "new"))
        for text in ("# Hi\n", f"{run.STATUS_START}\n", f"{run.STATUS_END}\n",
                     f"{run.STATUS_END}\n{run.STATUS_START}\n"):
            self.readme.write_bytes(text.encode())
            self.assertFalse(run.link_status(self.readme, "new"))
            self.assertEqual(self.readme.read_bytes(), text.encode())

    def test_status_replaces_only_its_own_block(self):
        image = f"{run.START}image{run.END}"
        before = f"{image}\r\n{run.STATUS_START}old{run.STATUS_END}\r\nbottom\r\n"
        self.readme.write_bytes(before.encode())
        self.assertTrue(run.link_status(self.readme, "new"))
        self.assertEqual(self.readme.read_bytes(), before.replace("old", "new").encode())
        self.assertFalse(run.link_status(self.readme, "new"))

    def test_only_the_marked_part_changes(self):
        self.readme.write_bytes(f"top\r\n{run.START}old{run.END}\r\nbottom\r\n".encode())
        self.assertTrue(run.link_image(self.readme, "hearth-abc.webp"))
        text = self.readme.read_bytes().decode()
        self.assertTrue(text.startswith(f"top\r\n{run.START}<img src=\"assets/hearth-abc.webp\""))
        self.assertTrue(text.endswith(f"{run.END}\r\nbottom\r\n"))
        self.assertNotIn("old", text)
        self.assertFalse(run.link_image(self.readme, "hearth-abc.webp"))


class ApiTests(unittest.TestCase):
    def test_issues_are_paged_sorted_and_exclude_pull_requests(self):
        pages = [[issue(n, at="2026-12-30T11:00:00Z") for n in range(100, 0, -1)],
                 [issue(101, at="2026-12-30T10:00:00Z"), issue(102, pull_request={})]]
        found = run.open_issues(lambda method, path: pages[int(path.rsplit("=", 1)[1]) - 1])
        self.assertEqual([i["number"] for i in found], [101, *range(1, 101)])

    def test_reply_comments_closes_and_locks(self):
        calls = []
        failed = run.reply([{"issue": 7, "outcome": "added", "ingredient": "moonpetal"}],
                           lambda *args: calls.append(args))
        self.assertEqual(failed, [])
        self.assertEqual([c[:2] for c in calls], [("POST", "/issues/7/comments"),
                                                  ("PATCH", "/issues/7"),
                                                  ("PUT", "/issues/7/lock")])
        self.assertIn("moonpetal", calls[0][2]["body"])
        self.assertEqual(calls[1][2]["state_reason"], "completed")

    def test_one_failing_issue_does_not_stop_the_rest(self):
        done = []

        def api(method, path, body=None):
            if path.startswith("/issues/1"):
                raise urllib.error.URLError("boom")
            done.append(path)

        results = [{"issue": n, "outcome": "limit", "ingredient": "pinecone"} for n in (1, 2)]
        self.assertEqual(run.reply(results, api), [1])
        self.assertEqual(len(done), 3)

    def test_every_outcome_has_a_message(self):
        for outcome in ("added", "duplicate", "limit", "expired", "unknown", "bad-user"):
            self.assertTrue(run.message(outcome, None))


if __name__ == "__main__":
    unittest.main()
