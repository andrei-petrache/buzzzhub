import http.client
import io
import json
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import ask_hook
import asks
import server

Q = {"questions": [{"question": "Ce culoare?", "header": "Culoare", "multiSelect": False,
                    "options": [{"label": "rosu", "description": ""}, {"label": "albastru", "description": ""}]}]}
BASH = {"hook_event_name": "PermissionRequest", "session_id": "s" * 36, "tool_name": "Bash",
        "tool_input": {"command": "mkdir x"}, "permission_suggestions": [{"type": "addRules", "behavior": "allow"}]}
ASK = {"hook_event_name": "PreToolUse", "session_id": "s" * 36, "tool_name": "AskUserQuestion", "tool_input": Q}


def later(d, answer):
    """Runs asks.wait(d) in a thread, answers it with answer(id) and returns (answer result, hook output)."""
    out = {}
    t = threading.Thread(target=lambda: out.update(hook=asks.wait(d, 5)))
    t.start()
    for _ in range(100):
        if asks.snapshot():
            break
        time.sleep(0.02)
    r = asks.answer(dict(answer, id=asks.snapshot()[0]["id"]))
    t.join(6)
    return r, out["hook"]


class Answers(unittest.TestCase):
    def test_allow_once_and_always(self):
        r, h = later(BASH, {"choice": "allow"})
        self.assertEqual(h["hookSpecificOutput"]["decision"], {"behavior": "allow"})
        r, h = later(BASH, {"choice": "always"})
        self.assertEqual(h["hookSpecificOutput"]["decision"]["updatedPermissions"], BASH["permission_suggestions"])

    def test_deny_tells_the_agent(self):
        r, h = later(BASH, {"choice": "deny", "message": "nu  acum"})
        self.assertEqual(h["hookSpecificOutput"]["decision"], {"behavior": "deny", "message": "nu acum"})
        r, h = later(ASK, {"choice": "deny"})
        self.assertEqual(h["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_question_echoes_the_questions(self):
        r, h = later(ASK, {"choice": "allow", "answers": {"Ce culoare?": "albastru"}})
        out = h["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "allow")
        self.assertEqual(out["updatedInput"], dict(Q, answers={"Ce culoare?": "albastru"}))

    def test_question_needs_every_answer(self):
        out = {}
        t = threading.Thread(target=lambda: out.update(hook=asks.wait(ASK, 1)))
        t.start()
        time.sleep(0.2)
        rid = asks.snapshot()[0]["id"]
        self.assertEqual(asks.answer({"id": rid, "choice": "allow", "answers": {}})["error"], "empty")
        self.assertEqual(asks.answer({"id": rid, "choice": "always"})["error"], "choice")
        t.join(3)
        self.assertEqual(out["hook"], {})                    # nobody answered: Claude asks the usual way
        self.assertEqual(asks.snapshot(), [])
        self.assertFalse(asks.answer({"id": rid, "choice": "deny"})["ok"])

    def test_other_events_are_not_held(self):
        for d in ({"hook_event_name": "PreToolUse", "tool_name": "Bash"}, dict(ASK, tool_input={}), {}):
            self.assertEqual(asks.wait(d, 5), {})

    def test_hooks_go_to_the_agents_started_here(self):
        with mock.patch.object(server, "load_config", return_value={}):
            flags = server._project_settings({"project": "x"})
        s = json.loads(Path(flags[flags.index("--settings") + 1]).read_text(encoding="utf-8"))
        self.assertIn("ask_hook.py", s["hooks"]["PermissionRequest"][0]["hooks"][0]["command"])
        self.assertEqual(s["hooks"]["PreToolUse"][0]["matcher"], "AskUserQuestion")


class Window(unittest.TestCase):
    """An agent open in a terminal: asked there and here, the first answer counts."""
    WQ = dict(ASK, hook_event_name="PermissionRequest")

    def test_question_through_the_permission_event(self):
        r, out = later(self.WQ, {"choice": "allow", "answers": {"Ce culoare?": "albastru"}})
        self.assertTrue(r["ok"])
        d = out["hookSpecificOutput"]
        self.assertEqual((d["hookEventName"], d["decision"]["behavior"]), ("PermissionRequest", "allow"))
        self.assertEqual(d["decision"]["updatedInput"], dict(Q, answers={"Ce culoare?": "albastru"}))
        r, out = later(self.WQ, {"choice": "deny"})
        self.assertEqual(out["hookSpecificOutput"]["decision"]["behavior"], "deny")

    def test_answered_in_the_window(self):
        with mock.patch.object(asks, "CHECK", 0.05), mock.patch.object(asks, "on_new") as tell:
            t = time.time()
            self.assertEqual(asks.wait(BASH, 5, alive=lambda: False), {})
        self.assertLess(time.time() - t, 2)
        self.assertEqual(asks.snapshot(), [])
        tell.assert_not_called()                             # answered there at once: no notice

    def test_the_hook_ended(self):
        with mock.patch.object(asks, "CHECK", 0.05):
            t = time.time()
            self.assertEqual(asks.wait(BASH, 5, gone=lambda: True), {})
        self.assertLess(time.time() - t, 2)
        self.assertEqual(asks.snapshot(), [])

    def test_a_sub_agents_request_does_not_block_its_lead(self):
        def req(id_, sub):
            return {"id": id_, "sid": "s", "sub": sub, "kind": "approval"}
        lead = {"id": "s", "status": "working", "asks": None, "activity": {"k": "busy"}}
        with mock.patch.object(asks, "snapshot", return_value=[req("1", "a"), req("2", "b")]):
            asks.mark([lead])
            self.assertEqual((lead["status"], lead["asks"], lead["sub_asks"], lead.get("ask")), ("working", None, 2, None))
            shown = dict(lead, asks="approval", status="stuck")     # its window shows that dialog
            asks.mark([shown])
            self.assertEqual(shown["ask"], "1")
        with mock.patch.object(asks, "snapshot", return_value=[req("1", "a"), req("3", "")]):
            asks.mark([lead])
            self.assertEqual((lead["status"], lead["ask"], lead["sub_asks"]), ("stuck", "3", 1))

    def test_two_hooks_one_request(self):
        got = []
        t = threading.Thread(target=lambda: got.append(asks.wait(BASH, 5)))
        t.start()
        while not asks.snapshot():
            time.sleep(0.01)
        self.assertEqual(asks.wait(dict(BASH, window=True), 5), {})
        self.assertEqual(len(asks.snapshot()), 1)
        asks.answer({"id": asks.snapshot()[0]["id"], "choice": "allow"})
        t.join(6)
        self.assertEqual(got[0]["hookSpecificOutput"]["decision"]["behavior"], "allow")

    def test_result_in_the_transcript(self):
        def row(t, **x):
            return json.dumps({"timestamp": t, "message": {"content": [x]}})
        use = row("2026-12-22T10:00:00Z", type="tool_use", id="a", name="Bash", input={"command": "x"})
        end = row("2026-12-22T10:00:09Z", type="tool_result", tool_use_id="a")
        at = asks.datetime.fromisoformat("2026-12-22T10:00:01+00:00").timestamp()
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "t.jsonl"
            f.write_text(use + "\n", encoding="utf-8")
            self.assertFalse(asks.answered(str(f), "Bash", {"command": "x"}, at))
            f.write_text(use + "\n" + end + "\n", encoding="utf-8")
            self.assertTrue(asks.answered(str(f), "Bash", {"command": "x"}, at))
            self.assertFalse(asks.answered(str(f), "Bash", {"command": "x"}, at + 60))     # an older, equal call
            self.assertFalse(asks.answered(str(f), "Bash", {"command": "y"}, at))
        self.assertFalse(asks.answered(None, "Bash", {}, 0))


class Install(unittest.TestCase):
    OWN = {"model": "opus", "hooks": {"PermissionRequest": [{"hooks": [{"type": "command", "command": "mine"}]}], "Stop": []}}

    def test_on_and_off_leave_the_rest_alone(self):
        with tempfile.TemporaryDirectory() as td:
            a, b = Path(td) / "a", Path(td) / "b"
            a.mkdir()
            (a / "settings.json").write_text(json.dumps(self.OWN), encoding="utf-8")
            self.assertTrue(asks.install([a, b], True))
            self.assertTrue(asks.install([a, b], True))         # twice: still one hook
            self.assertTrue(asks.installed(a) and asks.installed(b))
            rows = json.loads((a / "settings.json").read_text(encoding="utf-8"))["hooks"]["PermissionRequest"]
            self.assertEqual([r["hooks"][0]["command"] == "mine" for r in rows], [True, False])
            self.assertEqual(json.loads((a / "settings.json.before-buzzzhub").read_text(encoding="utf-8")), self.OWN)
            self.assertTrue(asks.install([a, b], False))
            self.assertEqual(json.loads((a / "settings.json").read_text(encoding="utf-8")), self.OWN)
            self.assertFalse(asks.installed(b))

    def test_a_broken_file_changes_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            a, b = Path(td) / "a", Path(td) / "b"
            a.mkdir(), b.mkdir()
            (b / "settings.json").write_text("{ oops", encoding="utf-8")
            self.assertFalse(asks.install([a, b], True))
            self.assertFalse((a / "settings.json").exists())
            self.assertEqual((b / "settings.json").read_text(encoding="utf-8"), "{ oops")

    def test_a_phone_cannot_turn_it_on(self):
        self.assertFalse(server.phone.allowed("/api/manage", {"op": "ask_windows", "on": True}))


class Hook(unittest.TestCase):
    def run_hook(self, reply, d=BASH):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        (Path(tmp.name) / "cache").mkdir()
        for f, v in (("port.txt", "1"), ("ask.key", "k" * 40)):
            (Path(tmp.name) / "cache" / f).write_text(v, encoding="utf-8")
        out = io.StringIO()
        stdin = mock.Mock(buffer=io.BytesIO(json.dumps(d, ensure_ascii=False).encode("utf-8")))
        with mock.patch.object(ask_hook, "HERE", Path(tmp.name)), mock.patch("sys.stdin", stdin), \
                mock.patch("sys.stdout", out), mock.patch("urllib.request.urlopen", reply):
            ask_hook.main()
        return out.getvalue()

    def test_prints_the_answer(self):
        body = {"hookSpecificOutput": {"hookEventName": "PermissionRequest"}}
        sent = {}

        def reply(req, timeout):
            sent.update(key=req.get_header("X-buzzzhub-key"), data=json.loads(req.data))
            return mock.MagicMock(__enter__=lambda s: io.BytesIO(json.dumps(body).encode()))
        self.assertEqual(json.loads(self.run_hook(reply, dict(BASH, tool_input={"command": "ș"}))), body)
        self.assertEqual((sent["key"], sent["data"]["tool_input"]["command"]), ("k" * 40, "ș"))

    def test_silent_when_buzzzhub_is_closed(self):
        self.assertEqual(self.run_hook(mock.Mock(side_effect=OSError("refused"))), "")
        self.assertEqual(self.run_hook(lambda req, timeout: mock.MagicMock(__enter__=lambda s: io.BytesIO(b"{}"))), "")


class Requests(unittest.TestCase):
    def setUp(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.port = srv.server_port

    def post(self, headers, body=BASH):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(c.close)
        c.request("POST", "/api/ask", json.dumps(body), dict({"Host": "127.0.0.1"}, **headers))
        r = c.getresponse()
        return r.status, r.read()

    def test_needs_the_key_and_no_page(self):
        k = {"X-BuzzzHub-Key": asks.key()}
        self.assertEqual(self.post({})[0], 403)
        self.assertEqual(self.post({"X-BuzzzHub-Key": "x"})[0], 403)
        self.assertEqual(self.post(dict(k, Origin=f"http://127.0.0.1:{self.port}"))[0], 403)

    def ask(self, body, live):
        with mock.patch.object(server, "running_sessions", return_value=live), mock.patch.object(server.time, "sleep"), \
                mock.patch.object(asks, "wait", return_value={"ok": 1}) as wait:
            return json.loads(self.post({"X-BuzzzHub-Key": asks.key()}, body)[1]), wait

    def test_a_window_is_asked_there_and_here(self):
        live = {"s" * 36: {"kind": "interactive", "status": "waiting"}}
        got, wait = self.ask(BASH, live)
        self.assertEqual(got, {"ok": 1})
        self.assertTrue(callable(wait.call_args.kwargs["alive"]))

    def test_a_sub_agent_waits_while_its_lead_works(self):
        with mock.patch.object(server, "running_sessions", return_value={"s" * 36: {"kind": "interactive", "status": "busy"}}), \
                mock.patch.object(asks, "wait", return_value={}) as wait:
            for body in (BASH, dict(BASH, agent_id="a1", transcript_path="C:/x/s.jsonl")):
                self.post({"X-BuzzzHub-Key": asks.key()}, body)
            later = time.time() + 60
            with mock.patch.object(server.time, "time", return_value=later):
                self.assertEqual([c.kwargs["alive"]() for c in wait.call_args_list], [False, True])
        self.assertEqual(Path(asks.transcript({"agent_id": "a1", "transcript_path": "C:/x/s.jsonl"})),
                         Path("C:/x/s/subagents/agent-a1.jsonl"))

    def test_a_question_is_not_kept_off_its_window(self):
        got, wait = self.ask(ASK, {"s" * 36: {"kind": "interactive", "status": "waiting"}})
        self.assertEqual(got, {})
        wait.assert_not_called()

    def test_the_hook_in_claude_settings_is_only_for_windows(self):
        for live in ({}, {"s" * 36: {"kind": "bg"}}):       # `claude -p`, and an agent that has our other hook
            got, wait = self.ask(dict(BASH, window=True), live)
            self.assertEqual(got, {})
            wait.assert_not_called()

    def test_a_closed_connection_ends_the_request(self):
        with mock.patch.object(server, "running_sessions", return_value={"s" * 36: {"kind": "bg"}}), \
                mock.patch.object(asks, "CHECK", 0.05):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            c.request("POST", "/api/ask", json.dumps(BASH), {"Host": "127.0.0.1", "X-BuzzzHub-Key": asks.key()})
            end = time.time() + 5
            while not asks.snapshot() and time.time() < end:
                time.sleep(0.01)
            time.sleep(0.3)
            self.assertEqual(len(asks.snapshot()), 1)       # still connected: it goes on waiting
            c.close()
            while asks.snapshot() and time.time() < end:
                time.sleep(0.01)
            self.assertEqual(asks.snapshot(), [])

    def test_only_the_page_answers(self):
        def post(headers):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            self.addCleanup(c.close)
            c.request("POST", "/api/manage", json.dumps({"op": "ask_answer", "id": "1", "choice": "allow"}),
                      dict({"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"}, **headers))
            return c.getresponse().status
        with mock.patch.object(asks, "answer", return_value={"ok": True}) as answer, mock.patch.object(server, "PORT", self.port):
            self.assertEqual(post({}), 403)
            self.assertEqual(post({"Origin": "https://example.com"}), 403)
            answer.assert_not_called()
            self.assertEqual(post({"Origin": f"http://127.0.0.1:{self.port}"}), 200)

    def test_a_relayed_message_says_how_to_ask(self):
        for text in server.SIGNATURE.values():
            self.assertIn("AskUserQuestion", text.format(who="me"))

    def test_allowed_by_claude_itself_ends_the_request(self):
        now = datetime.now(timezone.utc).isoformat()
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "t.jsonl"
            call = {"timestamp": now, "message": {"content": [
                {"type": "tool_use", "id": "1", "name": BASH["tool_name"], "input": BASH["tool_input"]}]}}
            f.write_text(json.dumps(call) + "\n", encoding="utf-8")
            body = dict(BASH, transcript_path=str(f), permission_mode="auto")
            _, wait = self.ask(body, {BASH["session_id"]: {"kind": "background", "status": "busy"}})
            still, quiet = wait.call_args.kwargs["alive"], wait.call_args.kwargs["quiet"]
            self.assertTrue(still())
            self.assertEqual(quiet, asks.QUIET)
            done = {"timestamp": datetime.fromtimestamp(time.time() + 1, timezone.utc).isoformat(), "message": {"content": [
                {"type": "tool_result", "tool_use_id": "1", "content": "ok"}]}}
            with open(f, "a", encoding="utf-8") as h:
                h.write(json.dumps(done) + "\n")
            self.assertFalse(still())

    def test_background_agent_waits_here(self):
        with mock.patch.object(server, "running_sessions", return_value={"s" * 36: {"kind": "bg"}}), \
                mock.patch.object(asks, "wait", return_value={"hookSpecificOutput": {"x": 1}}) as wait:
            self.assertEqual(json.loads(self.post({"X-BuzzzHub-Key": asks.key()})[1]), {"hookSpecificOutput": {"x": 1}})
        wait.assert_called_once()


if __name__ == "__main__":
    unittest.main()


class Notice(unittest.TestCase):
    def test_tells_without_the_command(self):
        r = {"sid": "s" * 36, "id": "1", "kind": "approval", "tool": "Bash", "input": {"command": "secret-thing"}}
        with mock.patch.dict(server._latest, {"s" * 36: {"title": "Lider", "project": "BuzzzHub"}}), \
                mock.patch.object(server, "load_config", return_value={}), \
                mock.patch.object(server.watch, "settings", return_value={"notify": True, "lang": "ro"}), \
                mock.patch.object(server.watch, "webhook", return_value="http://127.0.0.1:5678/x"), \
                mock.patch.object(server.automation, "PRIVATE", mock.Mock(is_file=lambda: True, read_text=lambda **k: "{}")), \
                mock.patch.object(server.automation.remote, "visible", return_value=True), \
                mock.patch.object(server.automation, "record"), \
                mock.patch.object(server.phone, "snapshot", return_value={"on": True, "host": "pc.t.ts.net"}), \
                mock.patch.object(server.webpush, "notify"), \
                mock.patch.object(server.watch, "toast") as toast, mock.patch.object(server.watch, "push") as push:
            server.tell_ask(r)
        alert = push.call_args.args[1]
        self.assertEqual(alert["name"], "Lider · BuzzzHub")
        self.assertIn("https://pc.t.ts.net/", alert["detail"])
        self.assertNotIn("secret", json.dumps(alert))
        self.assertEqual(server.watch.text(alert, "ro"), (alert["name"], alert["detail"]))
        toast.assert_called_once()

    def test_hidden_project_is_not_sent(self):
        with mock.patch.object(server, "load_config", return_value={}), \
                mock.patch.object(server.watch, "settings", return_value={"notify": False, "lang": "en"}), \
                mock.patch.object(server.watch, "webhook", return_value="http://127.0.0.1:5678/x"), \
                mock.patch.object(server.automation, "PRIVATE", mock.Mock(is_file=lambda: True, read_text=lambda **k: "{}")), \
                mock.patch.object(server.automation.remote, "visible", return_value=False), \
                mock.patch.object(server.watch, "push") as push:
            server.tell_ask({"sid": "x" * 36, "id": "1", "kind": "question", "tool": "AskUserQuestion"})
        push.assert_not_called()
