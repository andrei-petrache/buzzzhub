"""The other agent programs: made-up conversations in the form each program keeps them."""
import json
import os
import sqlite3
import subprocess
import tempfile
import time
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import engines
import reviews
import schedules
import server
import usage

NOW = time.time()
iso = lambda ago: datetime.fromtimestamp(NOW - ago, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
G, Q, C = (str(uuid.UUID(int=n)) for n in (1, 2, 3))
OC = "ses_made0up0one"


class Sealed(unittest.TestCase):
    """Every program's home is an empty folder of ours."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        self.work = self.dir / "work"
        self.work.mkdir()
        for p in (mock.patch.object(engines, "_home", lambda e: self.dir / e), mock.patch.object(engines, "RELAY", self.dir / "relay"),
                  mock.patch.object(server, "CONFIG", self.dir / "config.json"), mock.patch.object(server, "TRASH", self.dir / "trash"),
                  mock.patch.object(usage.INDEX, "files", {}), mock.patch.dict(reviews.RESULTS, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        engines._refs.update(t=0, v={})
        engines._oc.update(sig=None, rows=[])
        for d in (engines._talks, engines._head, engines.BG, engines.FAILED, engines._ended):
            d.clear()

    def lines(self, path, rows):
        f = self.dir / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def fill(self):
        cwd = str(self.work)
        self.lines(f"qwen/projects/w/chats/{Q}.jsonl", [
            {"type": "user", "timestamp": iso(60), "cwd": cwd, "gitBranch": "main", "message": {"parts": [{"text": "fix the bee"}]}},
            {"type": "assistant", "timestamp": iso(50), "model": "qwen3", "message": {"parts": [
                {"functionCall": {"id": "1", "name": "write_file", "args": {"file_path": "bee.py"}}}]},
             "usageMetadata": {"promptTokenCount": 100, "cachedContentTokenCount": 40, "candidatesTokenCount": 7}},
            {"type": "tool_result", "timestamp": iso(48), "message": {"parts": [
                {"functionResponse": {"id": "1", "response": {"output": "ok"}}}]}},
            {"type": "assistant", "timestamp": iso(45), "model": "qwen3", "message": {"parts": [{"text": "The bee flies."}]}}])
        self.lines("gemini/projects.json", [{"projects": {cwd: "w"}}])
        self.lines("gemini/tmp/w/chats/session-1.jsonl", [
            {"sessionId": G, "kind": "main"},
            {"id": "a", "type": "user", "timestamp": iso(60), "content": [{"text": "count the bees"}]},
            {"id": "b", "type": "gemini", "timestamp": iso(50), "model": "gemini-3-pro", "content": "",
             "tokens": {"input": 90, "cached": 30, "output": 5, "thoughts": 2}},
            {"id": "b", "type": "gemini", "timestamp": iso(50), "model": "gemini-3-pro", "content": "Seven bees.",
             "tokens": {"input": 90, "cached": 30, "output": 5, "thoughts": 2}}])
        self.lines(f"copilot/session-state/{C}/events.jsonl", [
            {"type": "session.start", "timestamp": iso(60), "data": {"context": {"cwd": cwd, "branch": "main"}, "selectedModel": "gpt-x"}},
            {"type": "user.message", "timestamp": iso(59), "data": {"content": "paint the hive"}},
            {"type": "tool.execution_start", "timestamp": iso(50), "data": {"toolCallId": "1", "toolName": "bash", "arguments": {"command": "ls"}}}])
        (self.dir / "opencode").mkdir()
        db = sqlite3.connect(self.dir / "opencode" / "opencode.db")
        db.executescript("create table session(id, parent_id, directory, title, time_created, time_updated);"
                         "create table message(id, session_id, time_created, time_updated, data);"
                         "create table part(id, message_id, session_id, time_created, time_updated, data)")
        ms = lambda ago: int((NOW - ago) * 1000)
        db.execute("insert into session values(?,?,?,?,?,?)", (OC, None, cwd, "Honey", ms(60), ms(40)))
        for n, (d, parts) in enumerate((
                ({"role": "user", "time": {"created": ms(60)}}, [{"type": "text", "text": "make honey"}]),
                ({"role": "assistant", "time": {"created": ms(55), "completed": ms(40)}, "providerID": "ollama", "modelID": "bee-1",
                  "finish": "tool-calls", "cost": 0, "tokens": {"input": 80, "output": 6, "cache": {"read": 10}}},
                 [{"type": "tool", "tool": "bash", "callID": "1", "state": {
                     "status": "error", "input": {"command": "rm x"}, "time": {"start": ms(50), "end": ms(45)},
                     "error": "The user rejected permission to use this specific tool call."}}]))):
            db.execute("insert into message values(?,?,?,?,?)", (f"m{n}", OC, ms(60 - n), ms(40), json.dumps(d)))
            for k, x in enumerate(parts):
                db.execute("insert into part values(?,?,?,?,?,?)", (f"p{n}{k}", f"m{n}", OC, ms(50), ms(40), json.dumps(x)))
        db.commit()
        db.close()
        return engines.refs(True)


class Reading(Sealed):
    def test_every_program(self):
        refs = self.fill()
        oc = engines.sid_of(OC)
        self.assertEqual(set(refs), {G, Q, C, oc})
        got = {s: engines.parse(r) for s, r in refs.items()}
        self.assertEqual([got[s]["first"] for s in (G, Q, C, oc)], ["count the bees", "fix the bee", "paint the hive", "make honey"])
        self.assertEqual([got[s]["model"] for s in (G, Q, C, oc)], ["gemini-3-pro", "qwen3", "gpt-x", "ollama/bee-1"])
        self.assertEqual({Path(got[s]["cwd"]) for s in got}, {self.work})
        self.assertEqual([got[s]["busy"] for s in (G, Q, C, oc)], [False, False, True, False])     # a refusal ends OpenCode's turn
        self.assertEqual([engines.usage_of(refs[s])["tok"] for s in (G, Q, oc)], [97, 107, 96])     # Gemini's repeated line counts once
        self.assertIn("The bee flies.", json.dumps(engines.chat(Q, "", False)))
        self.assertEqual(engines.chat(Q, engines.chat(Q, "", False)["sig"], False), {"same": True})
        self.assertTrue(engines.handoff(Q)["files"][0].endswith("bee.py"))

    def test_a_run_that_ended_is_not_working(self):
        ref = self.fill()[C]
        engines._ended[C] = time.time()
        self.assertFalse(engines.parse(ref)["busy"])

    def test_agents(self):
        self.fill()
        cfg = {"engine_names": {Q: "Queen"}, "engine_hidden": {G: 1}, "assignments": {}, "projects": []}
        rows = {a["id"]: a for a in server.engine_agents(cfg, NOW - 3600, NOW)}
        self.assertEqual((rows[Q]["title"], rows[Q]["status"], rows[Q]["engine_name"]), ("Queen", "waiting", "Qwen Code"))
        self.assertNotIn(G, rows)
        self.assertEqual(rows[engines.sid_of(OC)]["title"], "Honey")
        self.assertEqual(server.engine_agents(cfg, NOW + 60, NOW), [])

    def test_nothing_installed(self):
        self.assertEqual(engines.refs(True), {})


class Commands(Sealed):
    def test_no_text_or_wild_rights_on_the_command_line(self):
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.dir)}):
            for e in engines.ENGINES:
                for look in (False, True):
                    args, env = engines.command(e, new=str(uuid.uuid4()), model="x/y", look=look, cwd=self.work)
                    self.assertNotRegex(" ".join(args), r"yolo|allow-all|dangerously|-p\b")
                    self.assertIn("x/y", args)
                    if e == "opencode":
                        rights = json.loads(env["OPENCODE_PERMISSION"])
                        self.assertEqual((rights["bash"], rights.get("edit")), ("deny", "deny" if look else None))
            (self.work / "opencode.json").write_text('{"permission": {"bash": "allow"}}', encoding="utf-8")
            self.assertEqual(engines.command("opencode", cwd=self.work)[1], {})         # the user's own rules win

    def test_model_names(self):
        for good in ("ollama/bee-1", "gpt-5.2", "openrouter/a/b:free", "m@2"):
            self.assertEqual(engines.model_ok(good), good)
        for bad in ("", "-x", "a b", "a;b", "a&b", "a%PATH%", "x" * 101, None, 5, 'a"b'):
            self.assertIsNone(engines.model_ok(bad))

    def test_text_never_goes_into_a_cmd_file(self):
        import terminal
        a = {"id": Q, "engine": "qwen", "status": "waiting", "running": False, "cwd": str(self.work), "cwd_start": str(self.work), "title": "t", "project": "Hive"}
        self.fill()
        with mock.patch.object(terminal, "pick", return_value="cmd"), mock.patch.object(engines, "exe", return_value="qwen"), \
                mock.patch.object(engines, "in_window", return_value=False), \
                mock.patch.object(server, "engine_send", return_value=(True, "sent", {})) as send, \
                mock.patch.object(terminal, "open_window", return_value=(True, "cmd")) as window:
            self.assertEqual(server.engine_open(a, "x & calc", "en")[1], "sent")
            window.assert_not_called()
            self.assertEqual(server.engine_open(a, "", "en")[1], "opened")
        send.assert_called_once()
        self.assertEqual(window.call_args[0][3], ["call", "qwen", "--resume", Q])

    def test_busy_or_missing(self):
        self.fill()
        a = {"id": Q, "engine": "qwen", "status": "working", "running": True}
        with mock.patch.object(engines, "exe", return_value=None):
            self.assertEqual(server.engine_send(a, "x")[1], "eng_missing")
        with mock.patch.object(engines, "exe", return_value="qwen"):
            self.assertEqual(server.engine_send(a, "x")[1], "eng_busy")

    def test_delete_and_restore_leave_the_file(self):
        self.fill()
        f = next((self.dir / "qwen").rglob("*.jsonl"))
        before = f.read_bytes()
        a = {"id": Q, "engine": "qwen", "title": "Bee", "project": "Hive", "running": False}
        self.assertTrue(server.engine_delete(a)[0])
        self.assertIn(Q, server.load_config()["engine_hidden"])
        self.assertTrue(server.manage_trash("trash_restore", Q)[0])
        self.assertNotIn(Q, server.load_config()["engine_hidden"])
        server.engine_delete(a)
        self.assertEqual(server.manage_trash("trash_purge", Q)[1], "eng_purged")
        self.assertIn(Q, server.load_config()["engine_hidden"])
        self.assertEqual(f.read_bytes(), before)

    def test_schedule(self):
        s = {"name": "n", "text": "t", "folder": str(self.work), "account": "@qwen", "mode": "plan"}
        new = mock.Mock(return_value=(True, "agent_bg", {"id": Q}))
        with mock.patch.object(engines, "exe", return_value="qwen"):
            self.assertEqual(schedules.run(s, None, new), {"ok": True, "msg": "started", "id": Q, "account": "Qwen Code"})
            self.assertTrue(new.call_args[0][0]["look"])
            schedules.run(dict(s, mode="acceptEdits"), None, new)
            self.assertFalse(new.call_args[0][0]["look"])
        with mock.patch.object(engines, "exe", return_value=None):
            self.assertFalse(schedules.run(s, None, new)["ok"])


class Reviews(Sealed):
    def git(self, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.work, check=True, capture_output=True)

    def test_changes(self):
        self.assertIsNone(reviews.changes(self.work))
        self.git("init", "-q")
        self.assertIsNone(reviews.changes(self.work))
        (self.work / "a.py").write_text("one\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "first bee")
        what, text = reviews.changes(self.work)
        self.assertEqual(what, "last_commit")
        self.assertIn("+one", text)
        (self.work / "a.py").write_text("two\n", encoding="utf-8")
        (self.work / ".env").write_text("KEY=hunter2\n", encoding="utf-8")
        (self.work / "new.py").write_text("x\n", encoding="utf-8")
        what, text = reviews.changes(self.work)
        self.assertEqual(what, "uncommitted")
        self.assertIn("+two", text)
        self.assertIn("new.py", text)
        self.assertNotIn("hunter2", text)

    def test_who(self):
        self.assertIsNone(reviews.clean(None))
        self.assertIsNone(reviews.clean({"engine": "none"}))
        self.assertIsNone(reviews.clean({"engine": "qwen", "model": "a b"}))
        self.assertEqual(reviews.clean({"engine": "qwen", "account": "x"}), {"engine": "qwen", "model": ""})

    def test_nobody_is_chosen_and_the_choice_is_kept_only_when_asked(self):
        a = {"id": Q, "engine": "claude", "wsl": False, "cwd": str(self.work)}
        with mock.patch.dict(server._latest, {Q: a}), mock.patch.object(reviews, "start", return_value=(True, "review_started", {})) as start:
            self.assertEqual(server.review_agent(Q, {})[1], "review_who")
            server.review_agent(Q, {"engine": "qwen", "remember": True})
            server.review_agent(Q, {"engine": "codex", "remember": False})
            self.assertEqual(server.load_config()["reviewer"]["engine"], "qwen")        # another one, for once
            server.review_agent(Q, {})
            self.assertEqual(start.call_args[0][2]["engine"], "qwen")
            server.review_agent(Q, {"engine": "qwen", "remember": False})
            self.assertNotIn("reviewer", server.load_config())

    def test_result_and_hidden_conversation(self):
        made = []
        with mock.patch.object(engines, "exe", return_value="qwen"), mock.patch.object(reviews, "changes", return_value=("uncommitted", "+x")), \
                mock.patch.object(engines, "ask", return_value=("Line 3 is wrong", "", G)) as ask:
            self.assertTrue(reviews.start(Q, self.work, {"engine": "qwen", "model": ""}, "Qwen Code", made=made.append)[0])
            end = time.time() + 5
            while reviews.RESULTS[Q]["state"] == "running" and time.time() < end:
                time.sleep(0.01)
        self.assertEqual((reviews.RESULTS[Q]["state"], reviews.RESULTS[Q]["text"], made), ("done", "Line 3 is wrong", [G]))
        self.assertIn("+x", ask.call_args[0][1])


if __name__ == "__main__":
    unittest.main()
