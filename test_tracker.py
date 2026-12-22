import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dashboard import render
from tracker import TrackerError, parse_duration, run, save, score_channel

NOW = datetime(2026, 1, 31, tzinfo=timezone.utc)


def video(n, views, days_old, seconds=30, title="clip"):
    return {"id": f"v{n}", "title": title, "views": views, "seconds": seconds,
            "published": (NOW - timedelta(days=days_old)).isoformat()}


def uploads(extra=()):
    return [video(n, 1000, n + 3) for n in range(6)] + list(extra)


def broken(handle):
    raise TrackerError("boom")


class TrackerTests(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(parse_duration("PT1M5S"), 65)
        self.assertEqual(parse_duration("P1DT1H"), 90000)
        self.assertEqual(parse_duration(None), 0)

    def test_score_is_views_over_usual(self):
        top = max(score_channel("c", uploads([video(99, 5000, 1)]), NOW, 14), key=lambda v: v["score"])
        self.assertEqual((top["id"], top["score"], top["usual"]), ("v99", 5.0, 1000))

    def test_long_and_old_videos_are_left_out(self):
        scored = score_channel("c", uploads([video(98, 9000, 1, seconds=600), video(99, 9000, 40)]), NOW, 14)
        self.assertNotIn("v98", [v["id"] for v in scored])
        self.assertNotIn("v99", [v["id"] for v in scored])

    def test_too_few_videos_gives_no_score(self):
        self.assertEqual(score_channel("c", [video(n, 10, 3) for n in range(5)], NOW, 14), [])

    def test_one_broken_channel_is_partial(self):
        fetch = lambda h: broken(h) if h == "@bad" else ("Good", uploads())
        result = run(["@good", "@bad"], fetch, NOW, 14)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["problems"], ["@bad: boom"])
        self.assertTrue(result["videos"])

    def test_nothing_found_is_failed(self):
        self.assertEqual(run(["@quiet"], lambda h: ("Quiet", []), NOW, 14)["status"], "failed")
        self.assertEqual(run([], broken, NOW, 14)["status"], "failed")

    def test_failed_run_keeps_last_good_videos(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            good = save(run(["@a"], lambda h: ("A", uploads()), NOW, 14), out)
            save(run(["@a"], broken, NOW + timedelta(days=1), 14), out)
            stored = json.loads((out / "results.json").read_text(encoding="utf-8"))
            self.assertEqual(stored["status"], "failed")
            self.assertEqual(stored["videos"], good["videos"])
            self.assertEqual(stored["data_from"], good["data_from"])
            self.assertIn("The last run failed", (out / "dashboard.html").read_text(encoding="utf-8"))

    def test_titles_are_escaped(self):
        fetch = lambda h: ("A", uploads([video(99, 5000, 1, title="<script>x</script> __RAN_AT__")]))
        page = render(run(["@a"], fetch, NOW, 14))
        self.assertNotIn("<script>x", page)
        self.assertIn("__RAN_AT__", page)


if __name__ == "__main__":
    unittest.main()
