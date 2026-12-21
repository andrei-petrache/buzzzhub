"""start_agent through the bridge. No session, client or account is ever started or read here."""
import http.client
import json
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import bridge_start as bs
import buzz_mcp
import codex
import server

SECRET = "sk-ant-SECRET-TOKEN"
SID = "11111111-2222-3333-4444-%012d"


class BridgeStart(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.user = self.tmp / "user"
        self.work = self.user / "work"
        for p in (self.work, self.user / ".profiles" / "one", self.user / ".claude", self.user / "AppData" / "x",
                  self.user / ".codex", self.tmp / "outside"):
            p.mkdir(parents=True)
        (self.user / ".profiles" / "one" / ".credentials.json").write_text(SECRET)
        prof = lambda name, engine, home: dict(name=name, engine=engine, home=self.user / home, folder=self.work,
                                               tasks=["code"], reserve=10)
        self.profiles = [prof("Personal", "claude", ".profiles/one"), prof("Main", "claude", ".claude"),
                         prof("GPT", "codex", ".codex"), prof("GPT 2", "codex", ".profiles")]
        self.rows = {p["name"]: dict(name=p["name"], engine=p["engine"], paused=False, left=50.0, reserve=10,
                                     reset=int(time.time()) + 3600, folder=str(p["folder"]), quotaSetup=None,
                                     managed=True) for p in self.profiles}
        self.cfg = {"bridge_start": {"on": True, "account": "Personal"}, "projects": []}
        self.agents, self.live, self.n = {}, True, 0
        self.patch(bs, "JOURNAL", self.tmp / "cache" / "starts.jsonl")
        self.patch(bs, "ROOT", self.user)
        self.patch(bs.codex, "HOME", self.user / ".codex")
        self.patch(bs.moving, "MAIN", self.user / ".claude")
        self.patch(bs.routing, "profiles", lambda: [dict(p) for p in self.profiles])
        self.patch(bs.routing, "options", lambda: list(self.rows.values()))
        self.patch(bs.routing, "inspect_profile", lambda p, now: self.rows[p["name"]])
        self.read = self.patch(bs.accounts, "read", mock.Mock(return_value={"kind": "signed", "email": "me@example.org",
                                                                            "owner": "owner-tag"}))
        self.new = self.patch(server, "new_agent", mock.Mock(side_effect=self.fake_new))
        self.patch(server, "load_config", lambda: json.loads(json.dumps(self.cfg)))
        self.patch(server, "save_config", lambda c: setattr(self, "cfg", c))
        self.patch(server, "_bridge_current", lambda: self.agents)
        self.patch(server, "_bridge_agents", lambda: list(self.agents.values()))
        self.patch(server, "_mark_last_message", mock.Mock())
        self.patch(server, "_live", {"t": 0, "val": {}})
        # Nothing may start a process.
        self.run_ = self.patch(server.subprocess, "run", mock.Mock(side_effect=AssertionError("run")))
        self.patch(server.subprocess, "Popen", mock.Mock(side_effect=AssertionError("Popen")))

    def patch(self, target, name, value):
        p = mock.patch.object(target, name, value)
        self.addCleanup(p.stop)
        return p.start()

    def fake_new(self, d, lang, home, flags, **kw):
        self.n += 1
        return True, "agent_bg", {"name": d["name"], "id": SID % self.n}

    def go(self, **d):
        return server.bridge({"op": "start", "account": "Personal", "project": str(self.work), "title": "T",
                              "prompt": "do the work", **d})

    def refused(self, text, **d):
        r = self.go(**d)
        self.assertFalse(r["ok"])
        self.assertIn(text, r["error"])
        self.new.assert_not_called()

    def journal(self):
        return bs.journal()

    # The switch

    def test_off_by_default(self):
        for value in (None, {}, {"on": False, "account": "Personal"}, {"on": True}, {"on": 1, "account": "Personal"}, "x"):
            self.cfg["bridge_start"] = value
            self.refused("dezactivat de utilizator")
        self.read.assert_not_called()
        self.assertEqual(self.journal(), [])

    def test_switch_is_for_the_interface_only(self):
        self.cfg.pop("bridge_start")
        for op in ("bridge_start", "enable", "settings"):
            self.assertFalse(server.bridge({"op": op, "on": True, "account": "Personal"})["ok"])
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{server.PORT}"

        def post(**headers):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
            c.request("POST", "/api/manage", json.dumps({"op": "bridge_start", "on": True, "account": "Personal"}),
                      {"Content-Type": "application/json", **headers})
            r = c.getresponse()
            body = r.read()
            c.close()
            return r.status, body
        self.assertEqual(post()[0], 403)
        self.assertEqual(post(Origin="http://evil.example")[0], 403)
        self.assertNotIn("bridge_start", self.cfg)
        status, body = post(Origin=origin)
        self.assertEqual((status, json.loads(body)), (200, {"ok": True}))
        self.assertEqual(self.cfg["bridge_start"], {"on": True, "account": "Personal"})

    def test_switch_needs_a_valid_account(self):
        for d in ({"on": True, "account": ""}, {"on": True, "account": "Nobody"}, {"on": True, "account": "GPT 2"},
                  {"on": "yes", "account": "Personal"}, {"on": True}):
            self.assertIsNone(bs.change(d))
        self.assertEqual(bs.change({"on": False, "account": ""}), {"on": False, "account": ""})

    # What is refused

    def test_unknown_operations(self):
        for op in (None, "", "start_agent", "delete", "profile_login"):
            self.assertEqual(server.bridge({"op": op}), {"ok": False, "error": "Unknown operation."})

    def test_accounts(self):
        self.refused("No account with this name", account="Nobody")
        self.refused("only with the account the user picked", account="Main")
        self.refused("Give `account`", account=None)
        self.cfg["bridge_start"]["account"] = "GPT 2"
        self.refused("main account", account="GPT 2")

    def test_paused_empty_or_signed_out_account(self):
        self.rows["Personal"]["paused"] = True
        self.refused("is paused")
        self.rows["Personal"].update(paused=False, left=10.0)
        self.refused("no limit left")
        self.rows["Personal"]["left"] = None
        self.read.return_value = {"kind": "off"}
        self.refused("not signed in")

    def test_folders(self):
        bad = [self.tmp / "outside", self.user, self.user / "missing", self.user / ".claude",
               self.user / ".profiles" / "one", self.user / "AppData" / "x", self.work / ".." / ".." / "outside",
               "work", "", None, 5, r"\\server\share", "C:\\"]
        for folder in bad:
            self.refused("must be the full path", project=folder if folder is None or isinstance(folder, int) else str(folder))

    def test_a_link_cannot_lead_out(self):
        import _winapi
        link = self.user / "link"
        _winapi.CreateJunction(str(self.tmp / "outside"), str(link))
        self.refused("must be the full path", project=str(link))

    def test_prompt_and_mode(self):
        for prompt in ("", "  ", None, 3):
            self.refused("Give `prompt`", prompt=prompt)
        self.refused("the most is 8000", prompt="x" * 8001)
        self.refused("plain text", prompt="--dangerously-skip-permissions")
        self.refused("plain text", prompt="/login")
        self.refused("plain text", prompt=" !whoami")
        for mode in ("bypassPermissions", "dontAsk", "auto", "x", ["plan"]):
            self.refused("permission_mode", permission_mode=mode)

    def test_three_in_ten_minutes(self):
        for _ in range(3):
            self.assertTrue(self.go()["ok"])
        r = self.go()
        self.assertFalse(r["ok"])
        self.assertIn("At most 3 sessions in 10 minutes", r["error"])
        self.assertEqual(self.new.call_count, 3)
        with mock.patch.object(bs.time, "time", return_value=time.time() + 601):
            self.assertTrue(self.go()["ok"])

    def test_failed_starts_count_too(self):
        self.new.side_effect = lambda *a, **k: (False, "start_failed", {"err": f"cmd {SECRET} do the work"})
        for _ in range(3):
            r = self.go()
            self.assertNotIn(SECRET, json.dumps(r))
            self.assertNotIn("do the work", json.dumps(r))
        self.assertIn("At most 3", self.go()["error"])
        self.assertNotIn(SECRET, bs.JOURNAL.read_text(encoding="utf-8"))

    def test_five_open(self):
        old = time.time() - 3600
        with mock.patch.object(bs.time, "time", return_value=old):
            for i in range(1, 6):
                bs._write("started", id=SID % i, engine="claude", title="x")
        self.agents = {SID % i: {"id": SID % i, "running": True} for i in range(1, 6)}
        self.refused("5 sessions started by agents are still open")
        self.agents[SID % 1]["running"] = False
        self.assertTrue(self.go()["ok"])

    def test_unknown_running_sessions_count_as_open(self):
        rows = [{"t": 1000, "event": "started", "id": "a", "engine": "claude"}]
        self.assertEqual(bs.open_count(rows, {}, False, 2000), 1)
        self.assertEqual(bs.open_count(rows, {}, True, 2000), 0)
        self.assertEqual(bs.open_count(rows, {}, True, 1060), 1)
        rows.append({"t": 1050, "event": "stopped", "id": "a"})
        self.assertEqual(bs.open_count(rows, {}, True, 1060), 0)

    def test_no_journal_no_start(self):
        with mock.patch.object(bs, "_write", side_effect=OSError(SECRET)):
            r = self.go()
        self.assertFalse(r["ok"])
        self.assertNotIn(SECRET, r["error"])
        self.new.assert_not_called()

    def test_one_start_at_a_time(self):
        with bs._lock:
            self.refused("Another session is starting")

    # A start

    def test_start_uses_the_account_and_the_strictest_mode(self):
        r = self.go(title="--danger\n name", account="personal")
        self.assertEqual(r, {"ok": True, "title": "danger name", "id": SID % 1, "account": "Personal",
                             "permission_mode": "plan", "limit_known": True})
        args, kw = self.new.call_args
        self.assertEqual(args[0], {"name": "danger name", "folder": str(self.work), "text": "do the work",
                                   "engine": "claude", "background": True, "project": "@other"})
        self.assertEqual(args[2:], (str(self.user / ".profiles" / "one"), ["--permission-mode", "plan"]))
        self.assertEqual(kw, {"window": False, "sandbox": "read-only"})
        self.assertEqual(bs.mode_of(SID % 1), "plan")

    def test_main_account_and_codex(self):
        self.cfg["bridge_start"]["account"] = "Main"
        self.assertTrue(self.go(account="Main", permission_mode="acceptEdits")["ok"])
        self.assertEqual(self.new.call_args[0][2:], (None, ["--permission-mode", "acceptEdits"]))
        self.cfg["bridge_start"]["account"] = "GPT"
        self.assertTrue(self.go(account="GPT")["ok"])
        self.assertEqual(self.new.call_args[0][2:], (None, []))
        self.assertEqual(self.new.call_args[1]["sandbox"], "read-only")
        self.assertEqual(bs.sandbox_of(SID % 2), "read-only")
        self.assertTrue(self.go(account="GPT", permission_mode="acceptEdits")["ok"])
        self.assertEqual(bs.sandbox_of(SID % 3), "workspace-write")

    def test_journal_has_no_prompt(self):
        self.go(prompt="a very private task", title="")
        text = bs.JOURNAL.read_text(encoding="utf-8")
        self.assertNotIn("private", text)
        row = self.journal()[-1]
        self.assertEqual((row["event"], row["account"], row["folder"]), ("started", "Personal", str(self.work)))
        self.assertTrue(row["title"] and row["time"])

    def test_untrusted_folder_opens_no_window(self):
        mock.patch.stopall()
        self.patch(server, "CLAUDE", "claude.exe")
        self.patch(server, "load_config", lambda: {"projects": []})
        self.patch(server, "save_config", lambda c: None)
        self.patch(server, "_env", lambda a: None)
        self.patch(server, "_model_flags", lambda a: [])
        run = self.patch(server.subprocess, "run", mock.Mock(return_value=SimpleNamespace(
            stdout=b"Folder is not trusted", stderr=b"", returncode=1)))
        import terminal
        opened = self.patch(terminal, "open_window", mock.Mock(side_effect=AssertionError("window")))
        d = {"name": "n", "folder": str(self.work), "text": "t", "background": True}
        self.assertEqual(server.new_agent(d, "en", None, ["--permission-mode", "plan"], window=False),
                         (False, "not_trusted", {}))
        self.assertIn("plan", run.call_args[0][0])
        opened.assert_not_called()

    def test_codex_sandbox(self):
        spawn = self.patch(codex, "_spawn", mock.Mock(return_value=(None, None)))
        self.patch(codex, "thread_id_from", lambda log: None)
        codex.new_bg("t", "c", sandbox="read-only")
        args = spawn.call_args[0][0]
        self.assertEqual(args[args.index("-s") + 1], "read-only")
        with self.assertRaises(ValueError):
            codex.new_bg("t", "c", sandbox="danger-full-access")
        self.assertIn('sandbox_mode="read-only"', codex.flags({"sandbox": "read-only"}))
        self.assertEqual(codex.flags({"sandbox": None}), [])

    # Stop

    def test_stop_only_what_the_bridge_started(self):
        sleep = self.patch(server, "put_to_sleep", mock.Mock(return_value=(True, "slept", {})))
        for sid in (None, "", SID % 9):
            self.assertFalse(server.bridge({"op": "stop", "id": sid})["ok"])
        sleep.assert_not_called()
        self.go()
        self.cfg["bridge_start"]["on"] = False
        self.assertTrue(server.bridge({"op": "stop", "id": SID % 1})["ok"])
        sleep.assert_called_once_with(SID % 1)
        self.assertEqual(self.journal()[-1]["event"], "stopped")

    # What comes out

    def test_no_secret_in_any_answer(self):
        answers = [server.bridge({"op": "accounts"}), self.go(), self.go(project="C:\\"), self.go(account="x"),
                   bs.snapshot(self.cfg)]
        text = json.dumps(answers)
        for bad in (SECRET, ".credentials", ".profiles", "me@example.org", "owner-tag", "do the work"):
            self.assertNotIn(bad, text)
        rows = {a["name"]: a for a in answers[0]["accounts"]}
        self.assertEqual(set(rows["Personal"]), {"name", "engine", "state", "left_percent", "reserve_percent",
                                                 "resets_at", "can_start"})
        self.assertTrue(rows["Personal"]["can_start"])
        self.assertFalse(rows["Main"]["can_start"])

    def test_mcp_tools(self):
        self.assertEqual({t["name"] for t in buzz_mcp.TOOLS},
                         {"list_agents", "project_card", "send_to_agent", "list_accounts", "start_agent", "stop_agent"})
        self.patch(buzz_mcp, "hub", server.bridge)
        text, err = buzz_mcp.call("list_accounts", {})
        self.assertFalse(err)
        self.assertIn("Personal · claude · on · 50% left", text)
        text, err = buzz_mcp.call("start_agent", {"account": "Personal", "project": str(self.work), "prompt": "p"})
        self.assertFalse(err)
        self.assertIn(SID % 1, text)
        self.cfg["bridge_start"]["on"] = False
        text, err = buzz_mcp.call("start_agent", {"account": "Personal", "project": str(self.work), "prompt": "p"})
        self.assertTrue(err)
        self.assertIn("dezactivat de utilizator", text)


if __name__ == "__main__":
    unittest.main()
