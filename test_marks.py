"""Pinned and archived agents: archived ones come back by themselves, and nothing is lost when an agent is moved."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import marks


def agent(sid, status="sleeping", text="done", mtime=100, **more):
    return dict({"id": sid, "status": status, "last_text": text, "mtime": mtime}, **more)


class Marks(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = mock.patch.object(marks, "FILE", Path(d.name) / "marks.local.json")
        p.start()
        self.addCleanup(p.stop)

    def do(self, mark, *agents):
        return marks.act({"mark": mark, "ids": [a["id"] for a in agents]}, {a["id"]: a for a in agents})

    def seen(self, *agents, copied=None):
        marks.follow(list(agents), copied)
        return [(a["pin"], a["away"]) for a in agents]

    def test_pin_and_archive(self):
        a, b = agent("a"), agent("b")
        self.assertEqual(self.seen(a, b), [(False, False)] * 2)
        self.assertEqual(self.do("pin", a), (True, "mark_pin", {"n": 1, "left": 0}))
        self.assertEqual(self.seen(a, b), [(True, False), (False, False)])
        self.do("away", a, b)
        self.assertEqual(self.seen(a, b), [(False, True)] * 2)
        self.do("pin", a), self.do("back", b)
        self.assertEqual(self.seen(a, b), [(True, False), (False, False)])
        self.do("unpin", a)
        self.assertEqual(self.seen(a), [(False, False)])

    def test_who_works_or_asks_is_not_archived(self):
        a, b, c = agent("a", "working"), agent("b", asks=[1]), agent("c")
        self.assertEqual(self.do("away", a)[:2], (False, "mark_busy"))
        self.assertEqual(self.do("away", a, b, c), (True, "mark_away_some", {"n": 1, "left": 2}))
        self.assertEqual(self.seen(a, b, c), [(False, False), (False, False), (False, True)])

    def test_comes_back(self):
        later = 10 ** 11
        for name, now, away in (("nothing", agent("a"), True), ("only a note in its file", agent("a", mtime=later), True), ("a new answer", agent("a", text="more", mtime=later), False),
                                ("works", agent("a", "working"), False), ("needs you", agent("a", asks=[1]), False)):
            with self.subTest(name):
                self.do("away", agent("a"))
                self.assertEqual(self.seen(now), [(False, away)])
                self.assertEqual(self.seen(agent("a")), [(False, away)])                # and it stays so

    def test_goes_on_under_another_id(self):
        self.do("pin", agent("a"))
        self.assertEqual(self.seen(agent("c"), copied={"a": "b", "b": "c"}), [(True, False)])
        self.assertEqual(self.seen(agent("c")), [(True, False)])

    def test_bad_requests_and_a_damaged_file(self):
        for d in ({}, {"mark": "delete", "ids": ["a"]}, {"mark": "pin", "ids": "a"}, {"mark": "pin", "ids": [1]}):
            self.assertIsNone(marks.act(d, {}))
        for text in ("", "[]", '{"pin": 3, "away": {"a": 1}}'):
            marks.FILE.write_text(text)
            self.assertEqual(self.seen(agent("a")), [(False, False)])
        self.assertEqual(self.do("pin", agent("a"))[0], True)


if __name__ == "__main__":
    unittest.main()
