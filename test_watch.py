import json
import os
import tempfile
import threading
import time
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

import accounts
import claude_quota
import routing
import usage
import watch


def agent(burn, sid="a1", title="Constructor"):
    return {"id": sid, "title": title, "usage": {"minute": {"burn": burn}}}


def account(used, reset, stale=False, agents=()):
    return {"name": "Claude", "reserve": 10, "agents": list(agents),
            "windows": {"primary": {"used": used, "reset": reset, "stale": stale}}}


class WatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "cache" / "alerts.json"
        self.enterContext(patch.object(watch, "FILE", self.file))
        self.enterContext(patch.object(watch, "_history", None))
        self.now = time.time()

    def check(self, agents=(), profiles=(), later=0, cfg=None):
        return watch.check([{"agents": list(agents)}], list(profiles), cfg or {}, self.now + later)

    def test_context_reload_is_not_burning(self):
        s = usage._new_state()
        s["recent"] = [[self.now - 5, 230_000, 0, 228_000], [self.now - 2, 1500, 230_000, 900]]
        m = usage.minute(s, [], self.now)
        self.assertEqual((m["fresh"], m["burn"]), (231_500, 3_500))
        many = usage._new_state()
        many["recent"] = [[self.now - i, 20_000, 0, 5_000] for i in range(5)]
        self.assertEqual(usage.minute(many, [], self.now)["burn"], 100_000)     # small writes are new text
        many["recent"] = [[self.now - 1, 60_000, 0]]            # a row saved before the cache write was kept
        self.assertEqual(usage.minute(many, [], self.now)["burn"], 60_000)

    def test_burn_levels_and_quiet_time(self):
        self.assertEqual(self.check([agent(49_999)]), [])
        self.assertFalse(self.check([agent(50_000)])[0]["critical"])
        self.assertEqual(self.check([agent(60_000)], later=100), [])
        self.assertTrue(self.check([agent(100_000)], later=110)[0]["critical"])
        self.assertEqual(self.check([agent(60_000)], later=3650), [])       # the critical one still counts
        self.assertEqual(len(self.check([agent(60_000)], later=3800)), 1)
        self.assertEqual(len(self.check([agent(900, "b2")], cfg={"alerts": {"limit": 500}})), 1)

    def test_account_reported_once_per_window(self):
        low, high = account(89, self.now + 900), account(90, self.now + 900)
        self.assertEqual(self.check(profiles=[low]), [])
        self.assertEqual(self.check(profiles=[account(99, self.now + 900, stale=True)]), [])
        self.assertEqual(self.check(profiles=[high])[0]["value"], 90)
        for i in range(30):                                     # many agent alerts must not push it out
            self.check([agent(70_000, f"s{i}")], later=1)
        self.assertEqual(self.check(profiles=[high], later=2), [])
        watch.clear()
        with patch.object(watch, "_history", None):             # after a restart
            self.assertEqual(self.check(profiles=[high], later=3), [])
        self.assertEqual(len(self.check(profiles=[account(95, self.now + 19_000)], later=1000)), 1)

    def test_a_limit_reset_by_hand_warns_again(self):
        end = self.now + 9000
        self.assertEqual(len(self.check(profiles=[account(100, end)])), 1)
        self.assertEqual(self.check(profiles=[account(100, end)], later=1), [])
        self.assertEqual(self.check(profiles=[account(2, end)], later=2), [])
        self.assertEqual(self.check(profiles=[account(91, end)], later=3)[0]["value"], 91)
        self.assertEqual(self.check(profiles=[account(92, end)], later=4), [])

    def test_same_session_is_not_counted_twice(self):
        row = {"session": "xyz", "burn": 70_000}
        p = account(0, self.now + 9, agents=[row])
        self.assertEqual(len(self.check([agent(70_000, "1-xyz")], [p])), 1)

    def test_settings(self):
        self.assertEqual(watch.settings({"alerts": {"limit": True, "notify": 1, "lang": "xx"}}), watch.DEFAULTS)
        self.assertEqual(watch.settings({"alerts": "bad"}), watch.DEFAULTS)

    def test_webhook_only_on_this_computer(self):
        for url in ("http://127.0.0.1:5678/webhook/x", "http://localhost:5678/webhook/x"):
            self.assertEqual(watch.webhook({"alert_webhook": url}), url)
        for url in (None, 5, "", "https://example.com/x", "http://example.com/x", "http://localhost@example.com/x",
                    "http://localhost.example.com/x", "file:///c:/x", "http://[bad"):
            self.assertEqual(watch.webhook({"alert_webhook": url}), "")

    def test_push_sends_only_names_and_numbers(self):
        got = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.handle_request, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        alert = self.check([agent(120_000)])[0]
        self.assertTrue(watch.push(url, alert, "ro"))
        self.assertEqual(got, [{"title": "Constructor", "text": "120.000 tokeni noi în ultimul minut. Verifică agentul.",
                                "kind": "burn", "critical": True}])
        server.server_close()
        self.assertFalse(watch.push(url, alert, "ro"))          # n8n is off: no crash

    @unittest.skipUnless(os.name == "nt", "Windows notification")
    def test_toast_text_is_not_code(self):
        with patch("watch.subprocess.run") as run:
            run.return_value.returncode, run.return_value.stderr = 0, b""
            self.assertTrue(watch.toast("'); calc #", "$(calc)\n"))
            self.assertNotIn("calc", json.dumps(run.call_args.args[0]))
            self.assertEqual(run.call_args.kwargs["env"]["BUZZ_BODY"], "$(calc)")

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_router_opens_codex_without_daemon(self):
        root = self.file.parent.parent
        conf = root / "profiles.json"
        conf.write_text(json.dumps([dict(name="t", engine="codex", folder=str(root), home=str(root), tasks=["code"])]))
        with patch.object(routing, "CONFIG", conf), patch.object(routing, "started", {}), \
                patch.object(routing, "workers", {}), patch("routing.subprocess.Popen") as run, \
                patch("routing.codex.exe", return_value=str(root / "codex.exe")), \
                patch("routing.codex.window_flags", return_value=["--no-daemon"]):
            self.assertTrue(routing.launch(dict(profile="t", engine="codex", task="code", text="do it",
                                                folder=str(root.resolve())), None))
            self.assertEqual(run.call_args.args[0][1:], ["--no-daemon", "do it"])


class AccountTests(unittest.TestCase):
    NOW = datetime(2026, 12, 17, 15, 40).timestamp()
    TEXT = ("You are currently using your subscription\n\n"
            "Current session: 100% used · 2h 56m of 5h · resets Dec 17, 5:40pm (Europe/Bucharest)\n"
            "Current week (all models): 89% used · day 6 of 7 · resets Dec 18, 10pm (Europe/Bucharest)\n"
            "Current week (Fable): 44% used · resets Dec 18, 10pm (Europe/Bucharest)\n")

    def test_limits_from_usage_command(self):
        got = accounts.limits(self.TEXT, self.NOW)
        self.assertEqual((got["primary"]["used_percent"], got["secondary"]["used_percent"]), (100, 89))
        self.assertEqual(datetime.fromtimestamp(got["primary"]["resets_at"]), datetime(2026, 12, 17, 17, 40))
        self.assertEqual(datetime.fromtimestamp(got["secondary"]["resets_at"]), datetime(2026, 12, 18, 22, 0))
        free = routing.windows_of(accounts.limits("Current session: 0% used\n", self.NOW), self.NOW + 1)
        self.assertEqual((free["primary"]["used"], free["primary"]["reset"]), (0, None))
        self.assertEqual(accounts.limits("Current session: 40% used\nUnknown", self.NOW), {"observed": self.NOW})

    def test_reset_time(self):
        day = lambda t, now=self.NOW: datetime.fromtimestamp(accounts.reset_time(t, now))
        self.assertEqual(day("12am"), datetime(2026, 12, 18))
        self.assertEqual(day("Jan 2, 12:05pm"), datetime(2027, 1, 2, 12, 5))
        self.assertIsNone(accounts.reset_time("Feb 31, 5pm", self.NOW))
        self.assertIsNone(accounts.reset_time("soon", self.NOW))

    def test_old_status_line_cannot_change_the_number(self):
        w = lambda used, reset, at, **x: {"primary": dict(used_percent=used, resets_at=reset, observed=at, **x)}
        pick = lambda a, b: routing.merge(a, b)["primary"]
        self.assertEqual(pick(w(84, 5000, 99, raised=9), w(100, 5030, 50)), dict(used_percent=100, resets_at=5030, observed=50))
        self.assertEqual(pick(w(100, 5000, 99, raised=9), w(2, 5000, 50))["used_percent"], 2)     # reset by hand
        self.assertEqual(pick(w(8, 5000, 99, raised=70), w(2, 5000, 50))["used_percent"], 8)      # used since then
        self.assertEqual(pick(w(5, 5000, 99, raised=70), w(6, 5000, 50))["used_percent"], 6)
        self.assertEqual(pick(w(2, 5000, 99), w(100, 5000, 50))["used_percent"], 2)               # Codex: the newer
        self.assertEqual(pick(w(2, 5000, 40), w(100, 5000, 50))["used_percent"], 100)
        self.assertEqual(pick(w(84, 5000, 99), w(3, 23000, 50))["used_percent"], 3)        # a new window
        self.assertEqual(pick(w(84, 5000, 50), w(0, None, 99))["used_percent"], 0)
        self.assertEqual(routing.merge({}, None), {"observed": 0})

    def test_status_line_keeps_the_higher_number(self):
        data = lambda used, reset: {"rate_limits": {"five_hour": dict(used_percentage=used, resets_at=reset)}}
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            claude_quota.record(home, data(100, 5000), 10)
            got = claude_quota.record(home, data(84, 5000), 20)["primary"]
            self.assertEqual((got["used_percent"], got["raised"], got["observed"]), (100, 10, 20))
            self.assertEqual(claude_quota.record(home, data(100, 5000), 30)["primary"]["raised"], 10)
            self.assertEqual(claude_quota.record(home, data(2, 23000), 5001)["primary"]["used_percent"], 2)

    def test_answers_survive_a_restart(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(accounts, "LIMITS", Path(tmp) / "c" / "limits.json"):
            with patch.object(routing, "reported", {}):
                accounts.restore()                      # no file yet
                accounts.keep("home", {"observed": 5})
            with patch.object(routing, "reported", {}):
                accounts.restore()
                self.assertEqual(routing.reported, {"home": {"observed": 5}})

    def test_app_session_belongs_to_the_paying_account(self):
        s = usage._new_state()
        line = lambda **d: json.dumps(d, separators=(",", ":")).encode()
        pays = lambda who: line(type="attachment", attachment=dict(type="credential_org", accountUuid=who))
        usage._client(line(type="session-owner", accountUuid="terminal"), s)
        usage._client(line(type="user", entrypoint="claude-desktop"), s)
        usage._client(pays("personal"), s)
        usage._client(line(type="user", text='"entrypoint":"cli" "credential_org"'), s)     # only quoted in a text
        self.assertEqual((s["app"], s["payer"]), ("claude-desktop", usage.tag("personal")))
        out = {"profiles": [dict(name=n, engine="claude", agents=[], busy=False, elsewhere=e) for n, e in
                            (("Main", [dict(session="x", payer=s["payer"])]), ("Personal", []))],
               "projects": [{"agents": [dict(engine="claude", app=s["app"], payer=s["payer"],
                                             profile_key=usage.tag(str(Path("main"))))]}]}
        rows = [dict(name=n, engine="claude", home=Path(n.lower())) for n in ("Main", "Personal")]
        login = {"Main": dict(kind="signed", owner=usage.tag("terminal")),
                 "Personal": dict(kind="signed", owner=usage.tag("personal"))}
        with patch.object(routing, "profiles", return_value=rows), patch.object(accounts, "poll"), \
                patch.object(accounts, "lookup", side_effect=lambda p, c: login[p["name"]]):
            accounts.attach(out, None)
        self.assertEqual(out["projects"][0]["agents"][0]["profile"], "Personal")
        self.assertEqual([len(p["agents"]) for p in out["profiles"]], [0, 1])
        usage._client(line(type="user", entrypoint="cli"), s)
        self.assertEqual((s["app"], s["payer"]), ("cli", None))


if __name__ == "__main__":
    unittest.main()
