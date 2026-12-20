import runpy
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / ".agents/skills/pixel-art-code/scripts/review.py"
review = runpy.run_path(str(SCRIPT))["review"]


class ReviewTests(unittest.TestCase):
    def test_013_repeated_low_ratings(self):
        results = [review(i, "revise", "uneven outline") for i in range(4)]
        self.assertEqual([r["action"] for r in results], ["revise"] * 3 + ["stop"])
        self.assertEqual(results[-1]["reason"], "limit_reached")
        self.assertEqual(results[-1]["note"], "uneven outline")
        self.assertEqual(review(0, "revise", "eye", limit=0)["action"], "stop")
        self.assertEqual(review(1, "revise", "eye", stalled=True)["reason"], "stalled")

    def test_visual_check(self):
        self.assertEqual(review(0, "unavailable", "no viewer")["reason"], "visual_unverified")
        self.assertEqual(review(3, "accept", "clear")["reason"], "accepted")
        with self.assertRaises(ValueError):
            review(0, "accept", " ")
        with self.assertRaises(ValueError):
            review(4, "revise", "eye")
