import http.client
import io
import json
import tempfile
import threading
import time
import unittest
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

    def test_a_window_answers_for_itself(self):
        with mock.patch.object(server, "running_sessions", return_value={"s" * 36: {"kind": "interactive"}}):
            self.assertEqual(self.post({"X-BuzzzHub-Key": asks.key()}), (200, b"{}"))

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
