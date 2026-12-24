"""➕ New agent with a chosen account. No client, window or account is ever started or read here."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import server
import terminal


class AgentAccount(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        main, other = self.dir / "main", self.dir / "other"
        self.profiles = [dict(name="Main", engine="claude", home=main), dict(name="Personal", engine="claude", home=other),
                         dict(name="Held", engine="claude", home=self.dir / "held", paused=True),
                         dict(name="GPT", engine="codex", home=self.dir / "codex")]
        self.other = str(other)
        self.patch(server.moving, "MAIN", main)
        self.patch(server.routing, "profiles", lambda: self.profiles)

    def patch(self, target, name, value):
        p = mock.patch.object(target, name, value)
        self.addCleanup(p.stop)
        return p.start()

    def test_home(self):
        new = self.patch(server, "new_agent", mock.Mock(return_value=(True, "agent_term", {})))
        for account, engine, home in [("", "claude", None), ("Main", "claude", None),
                                      ("Personal", "claude", self.other), ("Personal", "codex", None)]:
            d = dict(account=account, engine=engine)
            self.assertTrue(server.agent_new(d, "ro")[0])
            new.assert_called_with(d, "ro", home)

    def test_refused(self):
        new = self.patch(server, "new_agent", mock.Mock())
        for account, code in [("Held", "account_paused"), ("Nobody", "no_account"), ("GPT", "no_account"),
                              (self.other, "no_account"), (["Personal"], "no_account")]:
            self.assertEqual(server.agent_new(dict(account=account))[:2], (False, code))
        new.assert_not_called()

    def test_no_client_output(self):
        self.patch(server, "new_agent", mock.Mock(return_value=(False, "not_started", {"out": self.other})))
        self.assertEqual(server.agent_new(dict(account="Personal")), (False, "not_started", {"out": ""}))

    def test_not_trusted_opens_window_on_that_account(self):
        self.patch(server, "CLAUDE", "claude")
        self.patch(server, "load_config", lambda: {})
        self.patch(server, "save_config", mock.Mock())
        self.patch(server, "log_message", mock.Mock())
        self.patch(server, "_project_settings", lambda a, cfg=None: [])
        self.patch(server, "_banner", lambda *a: [])
        self.patch(server.subprocess, "run",
                   mock.Mock(return_value=SimpleNamespace(returncode=1, stdout=b"Folder not trusted", stderr=b"")))
        window = self.patch(terminal, "open_window", mock.Mock(return_value=(True, "t")))
        r = server.agent_new(dict(account="Personal", name="N", folder=str(self.dir), text="hi", background=True))
        self.assertEqual(r[:2], (True, "agent_term_msg"))
        self.assertEqual(window.call_args.args[-1], {"CLAUDE_CONFIG_DIR": self.other})

    def start(self, run, window=False, **d):
        cfg = {"projects": [{"name": "Shop"}], "assignments": {}}
        self.patch(server, "CLAUDE", "claude")
        self.patch(server, "load_config", lambda: cfg)
        self.patch(server, "save_config", mock.Mock())
        self.patch(server, "_project_settings", lambda a, cfg=None: [])
        self.patch(server.time, "sleep", mock.Mock())
        self.log = self.patch(server, "log_message", mock.Mock())
        self.patch(server.subprocess, "run", run)
        r = server.agent_new(dict(name="N", folder=str(self.dir), text="hi", background=True, project="Shop", **d), window=window)
        return r, cfg["assignments"]

    def test_the_id_claude_really_gave(self):
        real = "8790e5b4-1d98-4ea8-8857-bd8b3efa25ba"
        def run(cmd, **k):
            out = json.dumps([{"id": "8790e5b4", "sessionId": real}, {"id": "other"}]) if "agents" in cmd else "backgrounded \x1b[36m8790e5b4\x1b[0m N"
            return SimpleNamespace(returncode=0, stdout=out.encode(), stderr=b"")
        r, placed = self.start(run)
        self.assertEqual((r[0], r[2]["id"], placed), (True, real, {real: "Shop"}))
        self.assertEqual(self.log.call_args.args[0]["id"], real)

    def test_nothing_stays_after_a_failed_start(self):
        r, placed = self.start(mock.Mock(return_value=SimpleNamespace(returncode=1, stdout=b"Folder not trusted", stderr=b"")))
        self.assertEqual((r, placed), ((False, "phone_trust", {"dir": str(self.dir)}), {}))
        r, placed = self.start(mock.Mock(return_value=SimpleNamespace(returncode=1, stdout=b"bad", stderr=b"")))
        self.assertEqual((r[1], placed), ("not_started", {}))

    def test_a_long_request_is_refused_not_cut(self):
        self.assertEqual(server.new_agent(dict(name="N", folder=str(self.dir), text="x" * 20001))[1], "text_long")


if __name__ == "__main__":
    unittest.main()
