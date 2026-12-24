"""The other agent programs: made-up conversations in the form each program keeps them."""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import acp_run
import asks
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
                  mock.patch.object(usage.INDEX, "files", {}), mock.patch.dict(reviews.RESULTS, clear=True),
                  mock.patch.object(reviews, "DIR", self.dir / "reviews")):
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

    def test_an_empty_second_file_does_not_hide_the_conversation(self):
        self.fill()
        self.lines("gemini/tmp/w/chats/session-2.jsonl", [{"sessionId": G, "kind": "main"}])
        r = engines.refs(True)[G]
        self.assertEqual((r["src"].name, engines.parse(r)["first"]), ("session-1.jsonl", "count the bees"))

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


PRETEND = """
    import json, sys
    out = lambda d: print(json.dumps(dict(d, jsonrpc="2.0")), flush=True)
    def ask(kind, **call):
        out({"id": 90, "method": "session/request_permission", "params": {"toolCall": dict(call, kind=kind, title="mkdir x"), "options": [
            {"optionId": "A", "kind": "allow_always"}, {"optionId": "a", "kind": "allow_once"}, {"optionId": "r", "kind": "reject_once"}]}})
        return json.loads(sys.stdin.readline())["result"]["outcome"].get("optionId")
    for line in sys.stdin:
        d = json.loads(line)
        m, p = d["method"], d["params"]
        if m == "session/load" and len(sys.argv) > 2:
            import os
            os.remove(sys.argv[2])
        if m == "session/set_mode" and p["modeId"] == "no":
            out({"id": d["id"], "error": {"code": 1, "message": "no", "data": {"details": "untrusted"}}})
            continue
        if m == "session/prompt":
            t = p["prompt"][0]["text"]
            got = ask("edit", locations=[{"path": t[5:]}]) if t.startswith("edit ") else ask("execute", rawInput={"command": "mkdir x"})
            open(sys.argv[1], "a", encoding="utf-8").write(t + "=" + str(got) + "\\n")
        if m == "session/set_config_option":
            out({"id": d["id"], "error": {"code": 1, "message": "model not found"}})
            continue
        out({"id": d["id"], "result": {"sessionId": "%s"} if m == "session/new" else {}})
""" % Q


class Approvals(Sealed):
    """acp_run.py with a pretend program that speaks the protocol."""
    def run_job(self, text="go", answers=(), more=(), **job):
        prog, seen = self.dir / "prog.py", self.dir / "seen.txt"
        prog.write_text(textwrap.dedent(PRETEND), encoding="utf-8")
        seen.unlink(missing_ok=True)
        self.asked, answers = [], list(answers)

        def ask(sid, tool, inp, always):
            self.asked.append((sid, tool, inp, always))
            return answers.pop(0)
        a = None
        with mock.patch.object(acp_run, "ask", ask), mock.patch("builtins.print"):
            a = acp_run.Agent(dict({"args": [sys.executable, str(prog), str(seen), *more], "cwd": str(self.work), "text": text, "native": None,
                                    "commands": "ask", "space": None, "model": None, "mode": None, "inside": False, "keep": None}, **job))
            try:
                a.run()
            finally:
                a.close()
                a.pr.stdout.close()
        return seen.read_text(encoding="utf-8").split("\n")[:-1] if seen.exists() else []

    def test_your_answer_reaches_the_program(self):
        self.assertEqual(self.run_job(answers=[("allow", "")]), ["go=a"])
        self.assertEqual(self.asked, [(Q, "Bash", {"command": "mkdir x"}, True)])
        self.assertEqual(self.run_job(answers=[("always", "")]), ["go=A"])
        self.assertEqual(self.run_job(answers=[("deny", "")]), ["go=r"])

    def test_a_no_with_a_message_goes_on_with_it(self):
        self.assertEqual(self.run_job(answers=[("deny", "use ls ș"), ("allow", "")]), ["go=r", "use ls ș=a"])

    def test_allow_and_refuse_do_not_ask(self):
        self.assertEqual(self.run_job(commands="allow"), ["go=a"])
        self.assertEqual(self.run_job(commands="deny"), ["go=r"])
        self.assertEqual(self.run_job(commands="allow", mode="no", answers=[("deny", "")]), ["go=r"])   # an untrusted folder still asks
        self.assertEqual(len(self.asked), 1)

    def test_only_files_in_the_folder_are_changed_without_a_question(self):
        ok, out = f"edit {self.work / 'a.py'}", f"edit {self.work / '..' / 'a.py'}"
        self.assertEqual(self.run_job(ok, inside=True), [ok + "=a"])
        self.assertEqual(self.run_job(out, inside=True, commands="allow", answers=[("deny", "")]), [out + "=r"])
        self.assertFalse(acp_run.inside({"kind": "edit"}, self.work))
        self.assertFalse(acp_run.inside({"kind": "execute", "locations": [{"path": "a"}]}, self.work))

    def test_a_deleted_conversation_is_put_back(self):
        f = self.dir / "chat.jsonl"
        f.write_bytes(b'{"id": 1}\n{"id": 2}\n')
        self.run_job(answers=[("allow", "")], native=G, keep=str(f), more=[str(f)])
        self.assertEqual(f.read_bytes(), b'{"id": 1}\n{"id": 2}\n')
        k = acp_run.Keep(f)
        f.write_bytes(b'{"id": 3}\n')
        self.assertTrue(k.check())
        self.assertEqual(f.read_bytes(), b'{"id": 1}\n{"id": 2}\n{"id": 3}\n')
        self.assertFalse(k.check())

    def test_a_wrong_model_is_told(self):
        with self.assertRaisesRegex(acp_run.Failed, "model not found"):
            self.run_job(model="x/y")

    def test_the_request_in_buzzzhub(self):
        """Over HTTP, with BuzzzHub closed at first; the agent's id is the one BuzzzHub knows."""
        from http.server import ThreadingHTTPServer
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        (self.dir / "cache").mkdir()
        got = []
        with mock.patch.object(acp_run, "HERE", self.dir), mock.patch.object(asks, "KEY", self.dir / "cache" / "ask.key"), \
                mock.patch.object(asks, "on_new", None), mock.patch.object(server, "running_sessions", return_value={}), \
                mock.patch.object(acp_run.time, "sleep", lambda s, wait=threading.Event().wait: wait(0.02)):
            t = threading.Thread(target=lambda: got.append(acp_run.ask(C, "Bash", {"command": "ls"}, True, 20)))
            t.start()
            asks.key()
            (self.dir / "cache" / "port.txt").write_text(str(srv.server_port), encoding="utf-8")
            end = time.time() + 10
            while not asks.snapshot() and time.time() < end:
                threading.Event().wait(0.02)
            r = asks.snapshot()[0]
            self.assertEqual((r["sid"], r["kind"], r["input"], r["can_always"]), (C, "approval", {"command": "ls"}, True))
            self.assertTrue(asks.answer({"id": r["id"], "choice": "always"})["ok"])
            t.join(10)
        self.assertEqual(got, [("always", "")])
        a = acp_run.Agent.__new__(acp_run.Agent)
        a.job, a.sid = {"space": str(engines._SPACE)}, OC
        self.assertEqual(a.known(), engines.sid_of(OC))

    def test_no_answer_is_a_no(self):
        with mock.patch.object(acp_run, "HERE", self.dir), mock.patch.object(acp_run.time, "sleep"):
            self.assertEqual(acp_run.ask(C, "Bash", {}, False, 0.05), ("deny", ""))

    def test_the_setting(self):
        self.assertEqual(server.engine_commands("qwen"), "ask")
        self.assertFalse(server.set_engine_commands({"engine": "claude", "commands": "allow"}))
        self.assertFalse(server.set_engine_commands({"engine": "qwen", "commands": "all"}))
        self.assertTrue(server.set_engine_commands({"engine": "qwen", "commands": "allow"}))
        self.assertEqual((server.engine_commands("qwen"), server.engine_commands("gemini")), ("allow", "ask"))
        import phone
        self.assertNotIn("engine_commands", phone.OPS)

    def test_command_lines(self):
        with mock.patch.object(engines, "exe", return_value="prog"), mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.dir)}):
            for e in engines.ENGINES:
                args, env, job = engines.acp(e, "secret text", self.work, model="x/y")
                self.assertNotIn("secret", " ".join(args + job["args"]))
                self.assertNotRegex(" ".join(job["args"]), r"yolo|allow-all")
                self.assertEqual(job["model"], "x/y" if e == "opencode" else None)
            self.assertEqual(json.loads(engines.acp("opencode", "t", self.work)[1]["OPENCODE_PERMISSION"])["bash"], "ask")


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
        a = {"id": Q, "engine": "claude", "wsl": False, "title": "backend", "cwd": str(self.work)}
        with mock.patch.dict(server._latest, {Q: a}), mock.patch.object(reviews, "start", return_value=(True, "review_started", {})) as start:
            self.assertEqual(server.review_agent(Q, {})[1], "review_who")
            server.review_agent(Q, {"engine": "qwen", "remember": True})
            server.review_agent(Q, {"engine": "codex", "remember": False})
            self.assertEqual(server.load_config()["reviewer"]["engine"], "qwen")        # another one, for once
            server.review_agent(Q, {})
            self.assertEqual(start.call_args[0][2]["engine"], "qwen")
            server.review_agent(Q, {"engine": "qwen", "remember": False})
            self.assertNotIn("reviewer", server.load_config())

    def reviewer(self, code):
        """A pretend Claude: a script that gets the question on its standard input."""
        (self.dir / "claude.py").write_text(textwrap.dedent(code), encoding="utf-8")
        f = self.dir / ("claude.cmd" if os.name == "nt" else "claude.sh")
        f.write_text(f'@"{sys.executable}" "{self.dir / "claude.py"}"\n' if os.name == "nt"
                     else f'#!/bin/sh\nexec "{sys.executable}" "{self.dir / "claude.py"}"\n', encoding="utf-8")
        f.chmod(0o755)
        return str(f)

    def begin(self, code, **more):
        with mock.patch.object(reviews, "changes", return_value=("uncommitted", "+x ș")):
            return reviews.start(Q, self.work, {"engine": "claude", "model": ""}, "Claude", self.reviewer(code), **more)

    def over(self, want="done"):
        end = time.time() + 30
        while (reviews.shown(Q) or {}).get("state") != want and time.time() < end:
            time.sleep(0.05)
        return reviews.shown(Q)

    def test_a_restart_does_not_stop_the_review(self):
        """The helper goes on without BuzzzHub; the new BuzzzHub finds the result and tells the phone that asked."""
        go = self.dir / "go"
        code = f"""
            import pathlib, sys, time
            text = sys.stdin.buffer.read().decode("utf-8")
            while not pathlib.Path({str(go)!r}).exists():
                time.sleep(0.05)
            sys.stdout.buffer.write(("Line 3 " + text[-4:]).encode("utf-8"))
        """
        with mock.patch.object(server.webpush, "notify") as notify:
            self.assertEqual(self.begin(code, title="backend", device="p1")[1], "review_started")
            self.assertEqual(self.begin(code)[1], "review_running")
            reviews.forget(Q)                           # one that runs stays
            self.assertEqual(reviews.shown(Q)["state"], "running")
            reviews.RESULTS.clear()                     # BuzzzHub is closed ...
            time.sleep(1.2)
            reviews.load()                              # ... and starts again
            self.assertEqual(reviews.shown(Q)["state"], "running")
            go.touch()
            r = self.over()
            self.assertEqual((r["state"], r["text"]), ("done", "Line 3 +x ș"))
            self.assertNotIn("device", r)
            notify.assert_called_once_with(f"review:{Q}", "backend", "The review is ready: Claude", Q, done=False, only="p1")
            reviews.sent(Q)
            reviews.RESULTS.clear()
            reviews.load()                              # told once, and still there
            self.assertTrue(reviews.shown(Q)["sent"])
            notify.assert_called_once()
        reviews.forget(Q)
        self.assertEqual((reviews.shown(Q), list(reviews.DIR.glob("*"))), (None, []))

    def test_a_reviewer_that_fails(self):
        with mock.patch.object(server.webpush, "notify") as notify:
            self.begin("import sys; sys.exit('not signed in')", title="backend")
            self.assertEqual(self.over("failed")["text"], "not signed in")
            self.assertEqual(notify.call_args[1], {"done": True, "only": None})     # others only if they want the ends

    def test_codex_says_why_not(self):
        r = mock.Mock(returncode=1, stdout=b"OpenAI Codex\n----\nmodel: x\nERROR: The model is not supported.\ncodex\n", stderr=b"")
        with mock.patch.object(reviews.subprocess, "run", return_value=r):
            self.assertEqual(reviews._codex("uncommitted", "", self.work, self.dir / "none.md"), (None, "The model is not supported."))

    def test_one_that_was_cut_off_ends_too(self):
        reviews._write(Q, {"state": "running", "t": 1, "what": "uncommitted", "by": "Codex", "run": "1", "lang": "en"})
        old = reviews._file(C)
        old.write_text("{}", encoding="utf-8")
        os.utime(old, (1, 1))
        with mock.patch.object(reviews, "QUIET", 1), mock.patch.object(server.webpush, "notify"):
            reviews.load()
            self.assertIn("interrupted", self.over("failed")["text"])
        self.assertFalse(old.exists())

    def test_other_programs_and_their_hidden_conversation(self):
        with mock.patch.object(engines, "ask", return_value=("Line 3", "", G)) as ask:
            got = reviews.work({"engine": "qwen", "model": "", "cwd": str(self.work), "prompt": "+x"})
        self.assertEqual((got, ask.call_args[0]), (("Line 3", "", G), ("qwen", "+x", str(self.work), "")))
        with mock.patch.object(server.webpush, "notify"):
            server._review_over(Q, {"state": "done", "by": "Qwen Code", "new": G})
        self.assertIn(G, server.load_config()["engine_hidden"])


if __name__ == "__main__":
    unittest.main()
