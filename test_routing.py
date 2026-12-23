import json
import os
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import routing
import usage
import claude_quota
import accounts


class RoutingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root / "profiles.json"
        self.profile = dict(name="test", engine="codex", folder=str(self.root), home=str(self.root), tasks=["code"])
        self.config.write_text(json.dumps([self.profile]))
        self.enterContext(patch.object(routing, "CONFIG", self.config))
        self.enterContext(patch.object(routing, "started", {}))
        self.enterContext(patch.object(routing, "workers", {}))
        self.enterContext(patch.object(routing, "MANAGED", self.root / "profiles"))
        self.now = time.time()

    def test_claude_status(self):
        data = {"session_id":"private", "rate_limits":{"five_hour":{"used_percentage":66,"resets_at":self.now+300}}}
        snap = claude_quota.snapshot(data,self.now)
        self.assertNotIn("private",json.dumps(snap))
        (self.root / "buzzz-quota.json").write_text(json.dumps(snap))
        self.config.write_text(json.dumps([dict(self.profile,engine="claude")]))
        self.assertEqual(routing.options()[0]["left"],34)
        self.assertIsNone(routing.remaining(snap,self.now+301))

    def test_partial_and_stale_quota(self):
        self.config.write_text(json.dumps([dict(self.profile,engine="claude")]))
        then = self.now - 1200
        claude_quota.record(self.root, {"rate_limits":{"five_hour":{"used_percentage":100,"resets_at":self.now+300},
                            "seven_day":{"used_percentage":88,"resets_at":self.now+8000}}}, then)
        claude_quota.record(self.root, {}, self.now)
        p = routing.options()[0]
        self.assertEqual(p["left"],0)
        self.assertTrue(p["windows"]["secondary"]["stale"])
        self.assertFalse(routing.eligible(p,"code",p["folder"]))
        snap=claude_quota.record(self.root, {"rate_limits":{"seven_day":{"used_percentage":89,"resets_at":self.now+8000}}},self.now)
        self.assertEqual(snap["primary"]["observed"],then)
        self.assertEqual(routing.remaining(snap,self.now+301),11)
        self.assertEqual(routing.windows_of(snap,self.now+8001),{})

    def test_login_refresh_does_not_flicker(self):
        p = routing.profiles()[0]
        key = (p["engine"],p["home"])
        signed = {"kind":"signed","email":"a@example.org"}
        with patch.object(accounts,"_cache",{key:(0,signed)}),patch.object(accounts,"_pending",set()),patch("accounts.threading.Thread") as thread:
            self.assertEqual(accounts.lookup(p,None,force=True),signed)
            with patch.object(accounts,"read",side_effect=OSError):
                thread.call_args.kwargs["target"]()
            self.assertEqual(accounts.lookup(p,None)["kind"],"retry")
            with patch.object(accounts,"read",return_value=signed):
                accounts.lookup(p,None,force=True)
                thread.call_args.kwargs["target"]()
            self.assertEqual(accounts.lookup(p,None),signed)

    def test_add_and_edit(self):
        d = dict(op="profile_add", profile="Claude 2", folder=str(self.root), engine="claude",
                 tasks=["review"], reserve=20)
        self.assertTrue(routing.manage(d, None))
        self.assertFalse(routing.manage(d, None))
        row = routing.options()[1]
        self.assertTrue(row["paused"] and row["managed"])
        self.assertFalse(routing.eligible(row, "review", row["folder"]))
        self.assertFalse(routing.manage(dict(d, op="profile_edit", reserve=-1), None))
        self.assertFalse(routing.manage(dict(d, op="profile_edit", folder="relative"), None))
        self.assertTrue(routing.manage(dict(d, op="profile_edit", reserve=40), None))
        self.assertFalse(routing.eligible(dict(routing.options()[1], paused=False, left=40), "review", row["folder"]))
        self.assertEqual(len(routing.options()),2)

    def test_pause_no_login(self):
        self.assertTrue(routing.manage(dict(op="profile_pause", profile="test", paused=True), None))
        self.assertTrue(routing.options()[0]["paused"])
        with patch("routing.subprocess.Popen") as run:
            self.assertFalse(routing.manage(dict(op="profile_login", profile="test"), None))
            run.assert_not_called()

    def test_quota_install_is_non_destructive(self):
        d = dict(op="profile_add", profile="Claude 2", folder=str(self.root), engine="claude",
                 tasks=["review"], reserve=20)
        self.assertTrue(routing.manage(d, None))
        p = routing.profiles()[1]
        settings = p["home"] / "settings.json"
        original = b'{"language":"ro"}'
        settings.write_bytes(original)
        self.assertTrue(routing.enable_quota(p))
        self.assertEqual(next(p["home"].glob("*.bak")).read_bytes(), original)
        saved = settings.read_bytes()
        self.assertEqual(json.loads(saved)["language"], "ro")
        self.assertIn(b"claude_quota.py", saved)
        self.assertTrue(routing.enable_quota(p))
        self.assertEqual(len(list(p["home"].glob("*.bak"))),1)
        self.assertEqual(settings.read_bytes(), saved)

    @unittest.skipUnless(os.name=="nt","Windows launcher")
    def test_login_check_required(self):
        d = dict(op="profile_add", profile="Work", folder=str(self.root), engine="claude",
                 tasks=["plan"], reserve=10)
        self.assertTrue(routing.manage(d,None))
        cli = str(self.root / "claude.exe")
        with patch("routing.subprocess.run") as run:
            run.return_value.returncode = 1
            self.assertFalse(routing.manage(dict(d,op="profile_pause",paused=False),cli))
            self.assertTrue(routing.options()[1]["paused"])
            run.return_value.returncode = 0
            self.assertTrue(routing.manage(dict(d,op="profile_pause",paused=False),cli))
            self.assertFalse(routing.options()[1]["paused"])
            self.assertEqual(run.call_args.args[0],[cli,"auth","status"])
            self.assertIn("CLAUDE_CONFIG_DIR",run.call_args.kwargs["env"])

    def test_workspace_lock(self):
        with patch("routing.subprocess.Popen") as run:
            proc = run.return_value
            proc.poll.return_value=None
            routing.workers["other"] = (self.root.resolve(),proc)
            self.assertTrue(routing.options()[0]["busy"])
            proc.poll.return_value=0
            self.assertFalse(routing.options()[0]["busy"])

    def test_ollama_local_only(self):
        self.assertFalse(routing.shorter("3 imagini", "4 poze"))
        self.assertFalse(routing.shorter("3 poze", "3 imagini"))
        with patch("routing.http.client.HTTPConnection") as http:
            r = http.return_value.getresponse.return_value
            r.status = 200
            r.read.return_value = b'{"models":[{"name":"llama3:latest","remote_host":"cloud"}]}'
            self.assertEqual(routing.brief("sample"), ("", ""))
            self.assertEqual(http.return_value.request.call_count,1)
            r.read.side_effect = [b'{"models":[{"name":"llama3:latest"}]}',b'{"done":true,"response":"short"}']
            self.assertEqual(routing.brief("long draft"),("short","llama3:latest"))
            r.read.side_effect = [b'{"models":[{"name":"llama3:latest"},{"name":"gemma4:12b"}]}',b'{"done":true,"response":"short"}']
            self.assertEqual(routing.brief("long draft"),("short","gemma4:12b"))
            self.assertIs(json.loads(http.return_value.request.call_args.args[2])["think"],False)
            self.assertEqual(http.call_args.args[0],"127.0.0.1")

    def test_usage(self):
        t = datetime.now(timezone.utc).isoformat()
        f = self.root / "agent.jsonl"
        row = dict(type="assistant", timestamp=t, message=dict(id="id1", model="opus",
                   usage=dict(input_tokens=20, output_tokens=10, cache_read_input_tokens=2000)))
        f.write_text((json.dumps(row)+"\n")*2)
        s = usage._scan(f, f.stat(), usage._new_state())
        self.assertEqual(usage.minute(s, [], time.time()), dict(
            fresh=30, cached=2000, requests=1, burn=30, speed=30, steps=1, again=0, reread=2000, subs={}, loop=None))
        self.assertEqual(usage.minute(s, [("child",s)], time.time())["fresh"], 60)
        self.assertEqual(usage.minute(s, [], time.time()+61)["fresh"], 0)

    def test_codex_open_file(self):
        f = self.root / "sessions/2026/01/01/rollout-test.jsonl"
        f.parent.mkdir(parents=True)
        ts = datetime.now(timezone.utc).isoformat()
        rate = dict(primary=dict(used_percent=20, resets_at=self.now+8000),
                    secondary=dict(used_percent=75, resets_at=self.now+9000))
        event = dict(timestamp=ts,payload=dict(type="token_count",rate_limits=rate,model_context_window=100))
        rec = dict(timestamp=ts,payload=dict(type="token_usage_record",response_id="a",
                   usage=dict(input_tokens=1200,cached_input_tokens=1000,output_tokens=30)))
        f.write_text(json.dumps(event)+"\n"+(json.dumps(rec)+"\n")*2)
        os.utime(f,(self.now-2000,self.now-2000))
        row = routing.options()[0]
        self.assertEqual(row["left"],25)
        self.assertEqual(row["agents"][0]["fresh"],230)
        self.assertTrue(row["busy"])
        self.assertIsNone(routing.remaining(dict(rate,observed=self.now-901),self.now))
        self.assertEqual(routing.remaining(dict(rate,observed=self.now+8001),self.now+8001),25)

    def test_scope_and_reserve(self):
        row = routing.options()[0]
        for task, folder in [("plan",row["folder"]),("code","elsewhere")]:
            self.assertFalse(routing.eligible(row, task, folder))
        for delta in [dict(left=10),dict(busy=True)]:
            self.assertFalse(routing.eligible(dict(row,**delta),"code",row["folder"]))
        self.config.write_text(json.dumps([self.profile]*2))
        self.assertIsNone(routing.options())

    @unittest.skipUnless(os.name=="nt","Windows launcher")
    def test_isolation_and_repeat(self):
        d = dict(profile="test",task="code",folder=str(self.root.resolve()),engine="codex",text="check")
        with patch.object(routing.codex,"exe",return_value=str(self.root / "codex.exe")), \
             patch.object(routing.codex,"window_flags",return_value=[]), \
             patch.dict(os.environ,OPENAI_API_KEY="test"), patch("routing.subprocess.Popen") as run:
            self.assertTrue(routing.launch(d,None))
            self.assertFalse(routing.launch(d,None))
            run.assert_called_once()
            env = run.call_args.kwargs["env"]
            self.assertEqual(env["CODEX_HOME"],d["folder"])
            self.assertNotIn("OPENAI_API_KEY",env)
            self.assertEqual(os.environ["OPENAI_API_KEY"],"test")


if __name__ == "__main__":
    unittest.main()
