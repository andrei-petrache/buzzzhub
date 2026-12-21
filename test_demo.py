"""The made-up approval of demo mode."""
import unittest
from unittest import mock

import demo


class DemoAsk(unittest.TestCase):
    def setUp(self):
        demo._answer.update(t=0.0, choice="")
        self.addCleanup(demo._answer.update, t=0.0, choice="")

    def review(self):
        s = demo.state()
        return s["asks"], next(a for p in s["projects"] for a in p["agents"] if a["title"] == "review")

    def test_answer_and_come_back(self):
        for choice, status in (("allow", "working"), ("always", "working"), ("deny", "waiting")):
            asks, a = self.review()
            self.assertEqual((asks[0]["id"], asks[0]["sid"], a["status"]), (a["ask"], a["id"], "stuck"))
            self.assertTrue(demo.answer({"id": a["ask"], "choice": choice}))
            self.assertFalse(demo.answer({"id": a["ask"], "choice": choice}))      # already answered
            asks, a = self.review()
            self.assertEqual((asks, a["asks"], a.get("ask"), a["status"]), ([], None, None, status))
            with mock.patch.object(demo, "AGAIN", 0):
                self.assertEqual(self.review()[1]["status"], "stuck")
            demo._answer.update(t=0.0)

    def test_bad_answers(self):
        self.assertFalse(demo.answer({"id": "other", "choice": "allow"}))
        self.assertFalse(demo.answer({"id": demo.ASK, "choice": "run"}))


if __name__ == "__main__":
    unittest.main()
