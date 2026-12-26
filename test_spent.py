import copy
import tempfile
import time
import threading
import unittest
from pathlib import Path
from unittest import mock

import spent
import usage

A, B, C = ("%08x-0000-4000-8000-000000000000" % n for n in (1, 2, 3))
DAY = 86400
NOW = time.mktime((2026, 3, 10, 12, 0, 0, 0, 0, -1))


def slot(ago, tok, cr, cost=1.0):
    return str(int((NOW - ago) // usage.SLOT)), {"tok": tok, "cr": cr, "cost": cost, "req": 1, "out": tok // 10}


def script(*slots, off=None):
    return {"off": off or 100 * len(slots), "slots": dict(slots)}


class Spent(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, value in (("FILE", Path(tmp.name) / "spent.json"), ("_kept", None)):
            p = mock.patch.object(spent, name, value)
            p.start()
            self.addCleanup(p.stop)

    def update(self, files, parents=None, known=None, guess=lambda sid, paths: None, copied=()):
        spent.update(files, parents or {}, known or {}, guess, copied)

    def report(self, project="Shop", names=("Shop", "Site")):
        return spent.report(project, set(names), "@other", {A: "a"}, NOW)

    def test_periods_and_sub_agents(self):
        self.update({f"p/{A}.jsonl": script(slot(0, 100, 90), slot(3 * DAY, 50, 0), slot(40 * DAY, 1000, 900)),
                     f"p/{A}/subagents/agent-1.jsonl": script(slot(0, 10, 0))}, known={A: "Shop"})
        r = self.report()
        self.assertEqual([r[k][:2] for k in ("today_sum", "week", "month", "total")], [[20, 90], [70, 90], [70, 90], [170, 990]])
        self.assertEqual((r["today"], r["first"], len(r["days"]), r["n"]), ("2026-03-10", "2026-01-29", 3, 1))
        self.assertEqual(r["agents"][0]["title"], "a")

    def test_a_moved_transcript_counts_once(self):
        old = script(slot(DAY, 100, 0))
        now = script(slot(DAY, 100, 0), slot(0, 7, 0))
        self.update({f"home1\\{A}.jsonl": old, f"home2\\{A}.jsonl": now, f"home3\\x\\{A}.jsonl": copy.deepcopy(old)}, known={A: "Shop"})
        self.assertEqual(self.report()["total"][0], 107)

    def test_a_copy_under_another_id_adds_only_what_is_new(self):
        first = {f"p/{B}.jsonl": script(slot(DAY, 100, 0))}
        self.update(first, known={B: "Shop"})
        for _ in range(2):
            self.update({f"p/{A}.jsonl": script(slot(DAY, 100, 0), slot(0, 7, 0)), **first}, known={A: "Shop", B: "Shop"})
            r = self.report()
            self.assertEqual((r["total"][0], [x["sum"][0] for x in r["agents"]]), (107, [100, 7]))

    def test_what_was_seen_stays_after_the_transcript_and_the_index_are_gone(self):
        self.update({f"p/{A}.jsonl": script(slot(DAY, 100, 0))}, known={A: "Shop"})
        with mock.patch.object(spent, "_kept", None):
            self.update({f"p/{B}.jsonl": script(slot(0, 5, 0))}, guess=lambda sid, paths: "Shop")
            self.assertEqual(self.report()["total"][0], 105)

    def test_a_rename_and_a_deleted_project(self):
        self.update({f"p/{A}.jsonl": script(slot(0, 100, 0))}, known={A: "Old"})
        self.assertEqual(self.report("@other")["total"][0], 100)
        spent.rename("Old", "Shop")
        self.assertEqual(self.report()["total"][0], 100)
        self.assertEqual([p["name"] for p in self.report(None)["projects"]], ["Shop"])

    def test_threads_of_other_programs_count_for_their_lead(self):
        self.update({f"rollout-1-{A}.jsonl": script(slot(0, 100, 0)), f"rollout-2-{B}.jsonl": script(slot(0, 7, 0))},
                    parents={B: A}, known={A: "Shop"})
        self.assertEqual((self.report()["total"][0], self.report()["n"]), (107, 1))

    def test_nothing_yet(self):
        self.assertEqual((self.report()["first"], self.report()["total"]), (None, [0, 0, 0]))
        self.assertEqual(self.report(None)["projects"], [])

    def test_a_broken_file_is_not_the_end(self):
        spent.FILE.write_text('{"agents": []}', encoding="utf-8")
        self.assertEqual(self.report()["n"], 0)


class Together(unittest.TestCase):
    def test_a_summary_waits_for_whoever_reads_new_bytes(self):
        """Two pages at once: one adds up an agent while the other adds an hour to it."""
        index, own, wrong = usage.Index(), usage._new_state(), []
        one = dict(usage._empty(), out=1, req=1)
        stop = time.time() + 0.6

        def write():
            n = 0
            while time.time() < stop:
                n += 1
                with index.lock:
                    usage._account(own, f"m{n % 500}", dict(one), 1e9 + n * 3600)
                    if n % 500 == 0:
                        own.update(usage._new_state())

        def read():
            while time.time() < stop:
                try:
                    index.summary(own, [])
                except RuntimeError as e:
                    wrong.append(e)
        threads = [threading.Thread(target=f) for f in (write, read, read)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(wrong, [])


class Gone(unittest.TestCase):
    def test_the_project_of_a_deleted_transcript_comes_from_its_folder(self):
        import server
        cfg = {"projects": [{"name": "Shop", "paths": ["online-shop"]}, {"name": "Site", "paths": ["work"]}], "shared_folders": ["work"]}
        guess = server._gone_project(cfg)
        self.assertEqual(guess(A, [f"x\\projects\\C--work-online-shop--claude-worktrees-a\\{A}.jsonl"]), "Shop")
        self.assertIsNone(guess(A, [f"x/projects/C--work-online-shopping/{A}.jsonl"]))


class Demo(unittest.TestCase):
    def test_the_demo_has_tokens(self):
        import demo
        rows = demo.spent(None)["projects"]
        one = demo.spent(rows[0]["name"])
        self.assertTrue(len(rows) > 1 and one["days"] and one["agents"][0]["title"])

    def test_the_demo_changes_no_settings(self):
        import server
        h = mock.Mock(path="/api/assign", remote=False)
        h.headers.get = lambda k, d=None: {"Content-Length": "2"}.get(k, d)
        h.rfile.read = lambda n: b'{"id": "%s", "project": "x"}' % A.encode()
        h._foreign = lambda: False
        with mock.patch.object(server.sys, "argv", ["server.py", "--demo"]), mock.patch.object(server, "save_config") as save, \
                mock.patch.object(server, "load_config", return_value={}):
            server.H._do_post(h)
        save.assert_not_called()
        h._result.assert_called_once_with((False, "demo", {}))


if __name__ == "__main__":
    unittest.main()
