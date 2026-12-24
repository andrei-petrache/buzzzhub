"""Notifications, search in conversations and the restart, without network and on made-up data."""
import base64
import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import search
import server
import webpush as w
from test_insight import says, use, user, write

PHONE = {"on": True, "host": "x", "devices": [{"id": "p1"}, {"id": "p2"}]}
END = "https://fcm.googleapis.com/fcm/send/abc"


class Push(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.phones = json.loads(json.dumps(PHONE))
        self.post = mock.Mock(return_value=201)
        for p in (mock.patch.object(w, "FILE", Path(tmp.name) / "push.json"), mock.patch.object(w, "_news", []),
                  mock.patch.object(w, "_read_to", {}), mock.patch.object(w, "_was", {}), mock.patch.object(w, "_post", self.post),
                  mock.patch.object(w.phone, "snapshot", side_effect=lambda: self.phones)):
            p.start()
            self.addCleanup(p.stop)

    def on(self, id_="p1", **d):
        self.assertTrue(w.manage({"op": "push_key"}, {"id": id_})["ok"])
        return w.manage({"op": "push_on", "endpoint": END + id_, **d}, {"id": id_})["ok"]

    def test_signature(self):
        d, data = 12345678901234567890, b"hello"
        s = w.sign(d, data)
        r, v, z = int.from_bytes(s[:32], "big"), int.from_bytes(s[32:], "big"), int.from_bytes(hashlib.sha256(data).digest(), "big")
        i = pow(v, -1, w.N)
        self.assertEqual(w._add(w._mul(z * i % w.N), w._mul(r * i % w.N, w._mul(d)))[0] % w.N, r)
        body = w.token(d, END).split(".")[1]
        self.assertEqual(json.loads(base64.urlsafe_b64decode(body + "=="))["aud"], "https://fcm.googleapis.com")

    def test_only_known_services(self):
        for bad in ("http://fcm.googleapis.com/x", "https://fcm.googleapis.com.evil.org/x", "https://127.0.0.1/x", "https://evilpush.apple.com/x",
                    "https://a@fcm.googleapis.com/x", "https://fcm.googleapis.com:99999/x", "https://fcm.googleapis.com:8443/x", "", None, 5):
            self.assertFalse(w.valid(bad), bad)
            self.assertFalse(w.manage({"op": "push_on", "endpoint": bad}, {"id": "p1"})["ok"], bad)
        for good in (END, "https://web.push.apple.com/x", "https://updates.push.services.mozilla.com/x", "https://wns2-par02p.notify.windows.com/w"):
            self.assertTrue(w.valid(good), good)

    def test_only_a_paired_phone(self):
        for op in ("push_key", "push_on", "push_off", "push_test"):
            self.assertFalse(w.manage({"op": op, "endpoint": END}, None)["ok"])
        self.assertEqual(w.notify("k", "t", "b", wait=True), 0)
        self.assertTrue(self.on())
        self.assertEqual(w.notify("k", "t", "b", wait=True), 1)
        self.phones["devices"].pop(0)                       # disconnected on the computer
        self.assertEqual(w.notify("k", "t", "b", wait=True), 0)
        self.phones.update(PHONE, on=False)
        self.assertEqual(w.notify("k", "t", "b", wait=True), 0)

    def test_news_and_finished(self):
        self.on("p1", done=True)
        self.on("p2")
        a = {"id": "s1", "title": "ops", "project": "Shop", "status": "working"}
        with mock.patch.object(w.threading, "Thread") as th:
            for status in ("working", "waiting", "waiting"):
                w.watch([dict(a, status=status)], False)
            self.assertEqual([x["device"] for x in th.call_args.kwargs["args"][0]], ["p1"])
            self.assertEqual(th.call_count, 1)
            w.watch([a], False)
            w.watch([dict(a, status="waiting", asks="approval")], False)
            self.assertEqual(th.call_count, 1)
            w.notify("ask:1", "ops", "Asks", "s1")
        self.assertEqual([n["key"] for n in w.news({"id": "p1"})], ["done:s1", "ask:1"])
        self.assertEqual([n["key"] for n in w.news({"id": "p1"})], ["ask:1"])      # a push must show something
        self.assertEqual([n["key"] for n in w.news({"id": "p2"})], ["ask:1"])
        self.assertEqual(w.news(None), [])

    def test_ended_subscription_is_forgotten(self):
        self.on("p1")
        self.post.return_value = 410
        self.assertEqual(w.notify("k", "t", "b", wait=True), 0)
        self.assertEqual(w._load()["subs"], [])


class Search(unittest.TestCase):
    def test_words_new_lines_and_deleted_files(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td, mock.patch.object(search, "FILE", Path(td) / "c" / "s.db"), \
                mock.patch.object(search.codex, "all_files", return_value=[]):
            f = write(Path(td) / "p" / "s1.jsonl", user(900, "vreau plăți cu cardul"),
                      says(800, {"type": "text", "text": "Plățile merg. " + "x " * 50}), says(700, use("1", "Read", file_path="plati.py")),
                      dict(says(600, {"type": "text", "text": "plati inside"}), isSidechain=True), user(500, "plati summary", isCompactSummary=True))
            go = lambda q: search.find(q, [Path(td)], wait=20)
            hits = go("plati")["hits"]
            self.assertEqual([(h["sid"], h["me"]) for h in hits], [("s1", False), ("s1", True)])
            self.assertIn("\x01Plățile\x02", hits[0]["text"])
            self.assertEqual(len(go("card plat")["hits"]), 1)
            for odd in ('"', "a", "", "plati OR x*", "NEAR(", "-"):
                self.assertTrue(go(odd)["ok"], odd)
            whole = json.dumps(user(100, "alte plati"), separators=(",", ":")).encode()
            with open(f, "ab") as h:
                h.write(whole[:40])
            self.assertEqual(len(go("plati")["hits"]), 2)
            with open(f, "ab") as h:
                h.write(whole[40:] + b"\n")
            self.assertEqual(len(go("plati")["hits"]), 3)
            f.unlink()
            self.assertEqual(go("plati")["hits"], [])


class Restart(unittest.TestCase):
    def go(self, code=0, asks=(), posts=(1,), able=True):
        done = mock.Mock(returncode=code, stderr=b"Traceback\nSyntaxError: bad")
        with mock.patch.object(server, "RESTART", mock.Mock() if able else None), mock.patch.object(server.asks, "snapshot", return_value=list(asks)), \
                mock.patch.object(server, "_posts", set(posts)), mock.patch.object(server.subprocess, "run", return_value=done), \
                mock.patch.object(server.threading, "Timer") as timer:
            r = server.restart()
            return r[1], timer.called

    def test_only_when_it_is_safe(self):
        self.assertEqual(self.go(), ("restart_ok", True))
        self.assertEqual(self.go(able=False), ("restart_no", False))
        self.assertEqual(self.go(asks=[{}]), ("restart_asks", False))
        self.assertEqual(self.go(posts=(1, 2)), ("restart_busy", False))
        self.assertEqual(self.go(code=1), ("restart_bad", False))


class OlderAgents(unittest.TestCase):
    def test_a_shorter_period_does_not_forget_them(self):
        now = time.time()
        with mock.patch.dict(server._latest, {"old": {"id": "old", "mtime": now - 2 * 86400}, "gone": {"id": "gone", "mtime": now - 60}}, clear=True), \
                mock.patch.object(server, "roots_cached", return_value=[]), mock.patch.object(server, "codex_agents", return_value=([], None)):
            server.state(1)
            self.assertEqual(set(server._latest), {"old"})


if __name__ == "__main__":
    unittest.main()
