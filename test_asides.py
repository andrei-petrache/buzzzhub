import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import asides
import phone
import server

A = "00000001-0000-4000-8000-000000000000"


class Asides(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.patch(asides, "DIR", self.dir / "asides")
        self.patch(asides, "_all", {})

    def patch(self, target, name, value):
        p = mock.patch.object(target, name, value)
        self.addCleanup(p.stop)
        return p.start()

    def ask(self, q, run):
        r = asides.start(A, q, run)
        end = time.time() + 5
        while r[0] and asides.rows(A)[-1]["state"] == "running" and time.time() < end:
            time.sleep(0.01)
        return r

    def test_an_answer_is_kept_after_a_restart(self):
        self.assertTrue(self.ask(" why? ", lambda text: ("because", "", {"new": 5, "read": 90}))[0])
        asides._all.clear()
        r = asides.rows(A)[0]
        self.assertEqual((r["q"], r["a"], r["state"], r["new"], r["read"]), ("why?", "because", "done", 5, 90))
        self.assertEqual(asides.shown(A), {"n": 1, "busy": False})

    def test_the_next_question_knows_the_one_before(self):
        seen = []
        self.ask("first", lambda text: ("one", "", {}))
        self.ask("second", lambda text: (seen.append(text), "two")[1:] + ("", {}))
        self.assertIn("Q: first\nA: one", seen[0])
        self.assertTrue(seen[0].endswith("second"))
        self.assertNotIn("one", asides.prompt("q", asides.rows(A)[:1], time.time() + asides.TALK + 60))

    def test_failures_close_the_question(self):
        self.ask("a", lambda text: (None, "no such model", {}))
        self.ask("b", mock.Mock(side_effect=subprocess.TimeoutExpired("x", 1)))
        self.assertEqual([(r["state"], r["a"]) for r in asides.rows(A)], [("failed", "no such model"), ("failed", "timeout")])

    def test_one_at_a_time_and_limits(self):
        asides._all[A] = [{"id": "x", "q": "q", "a": "", "t": 1, "state": "running"}]
        self.assertEqual(asides.start(A, "q", None)[1], "btw_busy")
        self.assertEqual(asides.start(A, "  ", None)[1], "btw_empty")
        self.assertEqual(asides.start(A, "x" * 4001, None)[1], "text_long")

    def test_left_open_when_buzzzhub_closed(self):
        asides.DIR.mkdir()
        asides._file(A).write_text(json.dumps([{"id": "x", "q": "q", "a": "", "t": 1, "state": "running"}]), encoding="utf-8")
        self.assertEqual(asides.rows(A)[0]["state"], "failed")
        asides.forget(A)
        self.assertEqual((asides.rows(A), asides.shown(A)), ([], None))

    def claude(self, home=None, **out):
        self.patch(server, "CLAUDE", "claude")
        self.patch(server, "_latest", {A: {"id": A, "engine": "claude", "model": "claude-opus-5-6", "effort": "high", "cwd": str(self.dir), "home": home}})
        self.patch(server, "load_config", lambda: {})
        self.patch(server.moving, "RELAY", self.dir)
        self.patch(server.moving, "inherited", lambda f: {"hooks": {"Stop": ["x"]}, "permissions": {"allow": ["Bash(*)"]}})
        self.patch(server.moving, "bridge_flag", lambda: [])
        got = dict({"result": "yes", "usage": {"input_tokens": 1, "output_tokens": 2, "cache_creation_input_tokens": 3, "cache_read_input_tokens": 40}}, **out)
        run = self.patch(asides.subprocess, "run", mock.Mock(return_value=SimpleNamespace(returncode=0, stdout=json.dumps(got).encode(), stderr=b"")))
        self.assertTrue(server.ask_aside(A, "why?")[0])
        end = time.time() + 5
        while asides.rows(A)[-1]["state"] == "running" and time.time() < end:
            time.sleep(0.01)
        return run.call_args.args[0]

    def test_claude_works_on_an_unsaved_copy_without_tools(self):
        for home in (None, str(self.dir / "other")):
            cmd = self.claude(home)
            self.assertIn("--fork-session", cmd)
            self.assertIn("--no-session-persistence", cmd)
            self.assertEqual(cmd[cmd.index("--permission-mode") + 1], "dontAsk")
            self.assertEqual((cmd[cmd.index("--model") + 1], cmd[cmd.index("--effort") + 1]), ("claude-opus-5-6", "high"))
            s = json.loads(Path(cmd[cmd.index("--settings") + 1]).read_text(encoding="utf-8"))
            self.assertEqual(s["hooks"], {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "exit 2"}]}]})
            r = asides.rows(A)[-1]
            self.assertEqual((r["a"], r["new"], r["read"]), ("yes", 6, 40))

    def test_an_error_of_claude_is_shown_as_one(self):
        self.claude(is_error=True, result="limit reached")
        self.assertEqual((asides.rows(A)[-1]["state"], asides.rows(A)[-1]["a"]), ("failed", "limit reached"))

    def test_codex_reads_only_and_leaves_no_thread(self):
        self.patch(asides.codex, "RELAY", self.dir)
        self.patch(asides.codex, "exe", lambda: "codex")
        def run(cmd, **k):
            Path(cmd[cmd.index("-o") + 1]).write_text("pelican", encoding="utf-8")
            return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        with mock.patch.object(asides.subprocess, "run", side_effect=run) as m:
            self.assertEqual(asides.codex_run(A, [], str(self.dir))("q"), ("pelican", "", {}))
        cmd = m.call_args.args[0]
        self.assertLess(cmd.index("read-only"), cmd.index("fork"))
        self.assertIn("--ephemeral", cmd)
        self.assertEqual(list(self.dir.glob("aside-*")), [])
        bad = SimpleNamespace(returncode=1, stdout=b'{"type":"error","message":"model not supported"}', stderr=b"")
        with mock.patch.object(asides.subprocess, "run", return_value=bad):
            self.assertEqual(asides.codex_run(A, [], str(self.dir))("q")[1], "model not supported")

    def test_who_can_be_asked(self):
        self.patch(server, "_latest", {A: {"id": A, "engine": "opencode"}})
        self.assertEqual(server.ask_aside(A, "q")[1], "btw_engine")
        self.assertEqual(server.ask_aside(A[:-1] + "9", "q")[1], "not_found")
        self.assertTrue(phone.allowed("/api/manage", {"op": "btw"}))


if __name__ == "__main__":
    unittest.main()
