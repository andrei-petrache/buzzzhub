"""Model and effort changes, restarts and stops. No client is started: every command is a stand-in."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import server
import webpush

OLD, NEW = "8790e5b4-1d98-4ea8-8857-bd8b3efa25ba", "f3bb9e06-feb8-420e-b220-1d9920a4314b"


class Restart(unittest.TestCase):
    def setUp(self):
        self.cfg = {"projects": [{"name": "Shop"}], "assignments": {OLD: "Shop"}}
        self.a = {"id": OLD, "title": "ops", "has_title": True, "project": "Shop", "engine": "claude", "wsl": False, "home": None,
                  "running": True, "mode": "background", "status": "working", "asks": None, "mtime": time.time() - 100, "cwd_start": "x"}
        self.trusted, self.runs, self.out, self.rm = True, [], "backgrounded · 8790e5b4 · ops", 0
        for name, new in dict(CLAUDE="claude", load_config=lambda: self.cfg, save_config=mock.Mock(), running_sessions=lambda: {},
                              _project_settings=lambda a, cfg=None: [], _launch_dir=lambda a: "x", _trusted=lambda *a: self.trusted).items():
            self.patch(server, name, new)
        self.patch(server.bridge_start, "mode_of", lambda sid: None)
        self.patch(server.time, "sleep", mock.Mock())
        self.patch(server.subprocess, "run", self.run_)
        self.notes = self.patch(webpush, "notify", mock.Mock())
        p = mock.patch.dict(server._latest, {OLD: self.a}, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def patch(self, *a):
        p = mock.patch.object(*a)
        self.addCleanup(p.stop)
        return p.start()

    def run_(self, cmd, **k):
        self.runs.append(cmd[1:])
        if "agents" in cmd:
            return SimpleNamespace(returncode=0, stderr=b"", stdout=json.dumps(
                [{"id": OLD[:8], "sessionId": OLD}, {"id": NEW[:8], "sessionId": NEW}]).encode())
        if "rm" in cmd:
            return SimpleNamespace(returncode=self.rm, stdout=b"", stderr=b"")
        if "--bg" in cmd:
            return SimpleNamespace(returncode=0 if self.out else 1, stdout=self.out.encode(), stderr=b"")
        return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")

    def ran(self, word):
        return [r for r in self.runs if word in r]

    def test_a_working_agent_is_never_stopped(self):
        for change in ({"status": "working"}, {"status": "stuck"}, {"status": "waiting", "asks": "approval"}):
            self.a.update({"asks": None, **change})
            self.assertEqual(server.set_model(OLD, None, "high"), (True, "model_after", {}))
        self.assertEqual(self.runs, [])
        server.apply_after_turn([dict(self.a, status="working")])
        server.apply_after_turn([dict(self.a, status="waiting", asks="question")])
        server.apply_after_turn([dict(self.a, status="waiting", asks=None, mtime=time.time())])
        self.assertEqual(self.runs, [])
        self.a.update(status="waiting", asks=None)
        server.apply_after_turn([self.a])
        self.assertEqual(self.ran("--bg")[0][-2:], ["--effort", "high"])
        self.assertEqual((self.cfg["after_turn"], self.cfg["pending"]), ({}, {}))

    def test_not_stopped_when_it_could_not_start_again(self):
        self.a["status"], self.trusted = "waiting", False
        self.assertEqual(server.set_model(OLD, None, "high"), (False, "model_untrusted", {"dir": "x"}))
        self.assertEqual(self.runs, [])

    def test_a_failed_restart_is_announced(self):
        self.a["status"], self.out = "waiting", ""
        self.assertEqual(server.set_model(OLD, None, "high")[:2], (False, "not_started"))
        self.assertEqual(len(self.ran("--bg")), 2)
        self.assertEqual(self.notes.call_args.args[0], "off:" + OLD)

    def test_a_copy_takes_the_place_of_the_old_one(self):
        self.a["status"], self.rm, self.out = "waiting", 1, "backgrounded · f3bb9e06 · ops"
        self.assertEqual(server.set_model(OLD, None, "high"), (True, "model_restarted", {"id": NEW}))
        self.assertEqual((self.cfg["copied"], self.cfg["assignments"]), ({OLD: NEW}, {NEW: "Shop"}))
        self.assertEqual((self.cfg["choice"][NEW]["effort"], self.cfg["pending"]), ("high", {}))

    def test_no_flags_when_the_record_is_kept(self):
        self.a.update(running=False, status="sleeping")
        self.cfg["choice"], self.rm = {OLD: {"effort": "high", "t": 1}}, 1
        self.assertTrue(server.start_background(self.a, "go on")[0])
        self.assertEqual(self.ran("--bg")[0], ["--resume", OLD, "--bg", "go on"])

    def test_a_stop_in_the_middle_is_announced(self):
        with mock.patch.object(webpush, "_was", {}), mock.patch.object(webpush, "_stopped", {}):
            webpush.watch([self.a], False)
            webpush.watch([dict(self.a, status="sleeping")], False)
            self.assertEqual(self.notes.call_args.args[0], "off:" + OLD)
            self.notes.reset_mock()
            webpush.watch([self.a], False)
            server._put_to_sleep(OLD)
            webpush.watch([dict(self.a, status="sleeping")], False)
            self.notes.assert_not_called()


class Trust(unittest.TestCase):
    def test_a_repository_is_trusted_by_itself(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "work" / "plain").mkdir(parents=True)
            (td / "work" / "repo" / ".git").mkdir(parents=True)
            tree = td / "work" / "repo" / "trees" / "a"
            tree.mkdir(parents=True)
            (tree / ".git").write_text("gitdir: x")
            say = lambda *names: (td / ".claude.json").write_text(json.dumps(
                {"projects": {(td / n).as_posix(): {"hasTrustDialogAccepted": True} for n in names}}))
            go = lambda n: server._trusted(td / n, td)
            self.assertIsNone(go("work"))
            say("work")
            self.assertEqual([go("work"), go("work/plain"), go("work/repo"), go("work/repo/trees/a")], [True, True, False, False])
            say("work/repo")
            self.assertEqual([go("work/plain"), go("work/repo/trees/a")], [False, True])


if __name__ == "__main__":
    unittest.main()
