"""⏰ Scheduled tasks."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import schedules

MON_9 = datetime(2026, 12, 21, 9, 0).timestamp()        # a Monday


def sched(**k):
    s, err = schedules.clean(dict(dict(name="Check", text="look at the tests", time="09:00", days=[0, 1, 2, 3, 4],
                                       folder=tempfile.gettempdir(), project="Haki"), **k), now=MON_9 - 86400 * 4)
    assert s, err
    return s


def prof(name, engine="claude"):
    return {"name": name, "engine": engine, "home": Path(tempfile.gettempdir()) / name}


def row(name, left, paused=False):
    return {"name": name, "left": left, "reserve": 10, "paused": paused, "reset": None}


class Schedules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(schedules, "STATE", Path(self.tmp.name) / "s.json")
        p.start()
        self.addCleanup(p.stop)

    def test_clean(self):
        for bad, code in ((dict(name=""), "name_needed"), (dict(text="/clear"), "sched_text"), (dict(text="!rm"), "sched_text"),
                          (dict(text="x" * 4001), "sched_text"), (dict(time="9:00"), "sched_time"), (dict(time="24:00"), "sched_time"),
                          (dict(days=[]), "sched_days"), (dict(days=[7]), "sched_days"), (dict(days=[True]), "sched_days"),
                          (dict(folder="relative"), "no_folder"), (dict(folder="C:/no/such/folder"), "no_folder")):
            d = dict(name="n", text="t", time="09:00", days=[0], folder=tempfile.gettempdir())
            d.update(bad)
            self.assertEqual(schedules.clean(d), (None, code), bad)
        s = sched(mode="bypassPermissions", days=[3, 1, 1])
        self.assertEqual((s["mode"], s["days"], s["on"]), ("plan", [1, 3], True))
        self.assertEqual(schedules.clean(dict(s, name="other"), s)[0]["id"], s["id"])

    def test_due(self):
        s = sched()
        self.assertEqual(schedules.due(s, MON_9 - 60, 0), (MON_9 - 3 * 86400, True))     # Friday's run, long missed
        self.assertEqual(schedules.due(s, MON_9 + 60, 0), (MON_9, False))
        self.assertEqual(schedules.due(s, MON_9 + 60, MON_9), (None, False))
        self.assertEqual(schedules.due(s, MON_9 + 3601, MON_9 - 3 * 86400), (MON_9, True))
        self.assertEqual(schedules.due(dict(s, on=False), MON_9 + 60, 0), (None, False))
        self.assertEqual(schedules.due(dict(s, since=MON_9 + 30), MON_9 + 60, 0), (None, False))   # made after 9:00
        self.assertEqual(schedules.due(sched(days=[6]), MON_9 + 60, 0)[0], MON_9 - 86400)           # Sunday
        self.assertEqual(schedules.next_run(sched(days=[1]), MON_9 + 60), MON_9 + 86400)

    def test_pick(self):
        s = sched()
        ps = [prof("A"), prof("B"), prof("C"), prof("D")]
        rows = {"A": row("A", 40), "B": row("B", 70), "C": row("C", None), "D": row("D", 99, paused=True)}
        with mock.patch.object(schedules.bridge_start, "startable", lambda p: True):
            self.assertEqual(schedules.pick(s, ps, rows)[0][0]["name"], "B")
            self.assertEqual(schedules.pick(dict(s, account="C"), ps, rows)[0][0]["name"], "C")
            self.assertIsNone(schedules.pick(dict(s, account="D"), ps, rows)[0])
            self.assertIn("no longer exists", schedules.pick(dict(s, account="Z"), ps, rows)[1])
            self.assertEqual(schedules.pick(s, ps, dict(rows, B=row("B", 5)))[0][0]["name"], "A")

    def test_tick(self):
        s = sched()
        calls = []
        def new_agent(d, lang, home, flags, window, sandbox):
            calls.append((d, flags, window, sandbox))
            return True, "agent_bg", {"id": f"sid{len(calls)}"}
        busy = set()
        with mock.patch.object(schedules.bridge_start, "_profiles", lambda: [prof("A")]), \
                mock.patch.object(schedules.bridge_start, "startable", lambda p: True), \
                mock.patch.object(schedules.routing, "inspect_profile", lambda p, now: row("A", 50)), \
                mock.patch.object(schedules.accounts, "read", lambda p, c: {"kind": "signed"}):
            schedules.tick({"schedules": [s]}, "claude", new_agent, busy.__contains__, MON_9 - 60)   # Friday: missed
            self.assertEqual(calls, [])
            for t in (MON_9 + 30, MON_9 + 60):
                schedules.tick({"schedules": [s]}, "claude", new_agent, busy.__contains__, t)
            self.assertEqual(len(calls), 1)
            d, flags, window, sandbox = calls[0]
            self.assertEqual((d["name"], d["project"], d["text"], d["background"], flags, window, sandbox),
                             ("⏰ Check", "Haki", "look at the tests", True, ["--permission-mode", "plan"], False, "read-only"))
            busy.add("sid1")                                   # Tuesday: still working from Monday, so it waits
            schedules.tick({"schedules": [s]}, "claude", new_agent, busy.__contains__, MON_9 + 86400 + 60)
            self.assertEqual(len(calls), 1)
            busy.clear()
            schedules.tick({"schedules": [s]}, "claude", new_agent, busy.__contains__, MON_9 + 86400 + 120)
            self.assertEqual(len(calls), 2)
            runs = schedules.snapshot({"schedules": [s]}, MON_9 + 86400 + 180)[0]["runs"]
            self.assertEqual([(r["ok"], r["msg"][:6]) for r in runs], [(False, "missed"), (True, "starte"), (True, "starte")])
            # a start that fails is written down once and not repeated every tick
            fail = lambda *a, **k: (False, "not_trusted", {})
            for t in (MON_9 + 2 * 86400 + 60, MON_9 + 2 * 86400 + 90):
                schedules.tick({"schedules": [s]}, "claude", fail, busy.__contains__, t)
            runs = schedules.read_state()[s["id"]]["runs"]
            self.assertEqual(sum(not r["ok"] for r in runs), 2)
            self.assertIn("trusted", runs[-1]["msg"])

    def test_save_delete_run_now(self):
        cfg = {}
        ok, code, _ = schedules.save(cfg, dict(name="A", text="t", time="10:00", days=[1], folder=tempfile.gettempdir()))
        self.assertTrue(ok)
        sid = cfg["schedules"][0]["id"]
        self.assertEqual(schedules.save(cfg, {"id": "nope"})[1], "not_found")
        self.assertEqual(schedules.save(cfg, dict(cfg["schedules"][0], folder="C:/no/such"))[1:], ("no_folder", {"dir": "C:/no/such"}))
        with mock.patch.object(schedules, "run", lambda s, c, n: {"ok": False, "msg": "no account can start it now"}):
            self.assertEqual(schedules.run_now(cfg, sid, "claude", None), (False, "sched_failed", {"why": "no account can start it now"}))
        self.assertEqual(schedules.read_state()[sid]["last"], 0)     # a manual run does not skip the planned one
        self.assertEqual(schedules.delete(cfg, sid)[:2], (True, "sched_deleted"))
        self.assertEqual(cfg["schedules"], [])


if __name__ == "__main__":
    unittest.main()
