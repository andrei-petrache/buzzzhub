"""The config file under concurrent use, and who may talk to the local server."""
import http.client
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import server


class Config(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = mock.patch.object(server, "CONFIG", Path(tmp.name) / "config.json")
        p.start()
        self.addCleanup(p.stop)
        self.cfg = {"projects": [{"name": f"p{i}", "description": "ș" * 300} for i in range(50)]}
        server.save_config(self.cfg)

    def test_never_read_half_written(self):
        stop, bad = threading.Event(), []

        def read():
            while not stop.is_set():
                if server.load_config() != self.cfg:
                    bad.append(1)
        readers = [threading.Thread(target=read) for _ in range(3)]
        for t in readers:
            t.start()
        try:
            for _ in range(100):
                server.save_config(self.cfg)
        finally:
            stop.set()
            for t in readers:
                t.join()
        self.assertEqual(bad, [])
        self.assertEqual([f.name for f in server.CONFIG.parent.iterdir()], ["config.json"])

    def test_two_changes_at_once_are_both_kept(self):
        one, two = server.load_config(), server.load_config()
        one["assignments"] = {"a": "p1", "b": "p1"}
        one["choice"] = {"a": {"model": "opus"}}
        server.save_config(one)
        two.setdefault("assignments", {})["c"] = "p2"
        two["projects"][0]["emoji"] = "x"
        server.save_config(two)
        got = server.load_config()
        self.assertEqual(got["assignments"], {"a": "p1", "b": "p1", "c": "p2"})
        self.assertEqual(got["choice"], {"a": {"model": "opus"}})
        self.assertEqual(got["projects"][0]["emoji"], "x")

    def test_removals_and_a_second_save(self):
        server.save_config(dict(self.cfg, assignments={"a": "1", "b": "1"}))
        one, two = server.load_config(), server.load_config()
        one["assignments"].pop("a")
        server.save_config(one)
        two["assignments"]["b"] = "2"
        server.save_config(two)
        self.assertEqual(server.load_config()["assignments"], {"b": "2"})
        one["assignments"]["d"] = "3"                # read before two was saved
        server.save_config(one)
        self.assertEqual(server.load_config()["assignments"], {"b": "2", "d": "3"})

    def test_many_threads(self):
        def add(i):
            for k in range(10):
                cfg = server.load_config()
                cfg.setdefault("assignments", {})[f"{i}-{k}"] = "p"
                server.save_config(cfg)
        threads = [threading.Thread(target=add, args=(i,)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        got = server.load_config()
        self.assertEqual(len(got["assignments"]), 60)
        self.assertEqual(got["projects"], self.cfg["projects"])

    def test_a_failed_read_does_not_erase_the_file(self):
        with mock.patch.object(Path, "read_text", side_effect=PermissionError):
            cfg = server.load_config()
        self.assertEqual(cfg, {"projects": [], "assignments": {}})
        cfg["assignments"]["a"] = "p1"
        server.save_config(cfg)
        self.assertEqual(server.load_config(), dict(self.cfg, assignments={"a": "p1"}))

    def test_file_held_by_another_program(self):
        with mock.patch.object(Path, "replace", side_effect=PermissionError), mock.patch.object(server.time, "sleep"):
            server.save_config({"projects": []})
        self.assertEqual(server.load_config(), {"projects": []})


class Requests(unittest.TestCase):
    def setUp(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.port = srv.server_port

    def ask(self, method, path, host, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(c.close)
        c.request(method, path, body, {"Host": host})
        return c.getresponse().status

    def test_only_under_a_local_name(self):
        for host in ("127.0.0.1", f"127.0.0.1:{self.port}", f"LOCALHOST:{self.port}"):
            self.assertEqual(self.ask("GET", "/studio.css", host), 200, host)
        with mock.patch.object(server, "state", side_effect=AssertionError("state")), \
                mock.patch.object(server, "bridge", side_effect=AssertionError("bridge")):
            for host in ("example.org", f"example.org:{self.port}", "127.0.0.1.example.org", "localhost@example.org", ""):
                self.assertEqual(self.ask("GET", "/api/state", host), 403, host)
                self.assertEqual(self.ask("POST", "/api/bridge", host, "{}"), 403, host)

    def test_body_must_be_an_object(self):
        for body in ([], "x", 1, None):
            self.assertEqual(self.ask("POST", "/api/bridge", "127.0.0.1", json.dumps(body)), 400, body)


if __name__ == "__main__":
    unittest.main()
