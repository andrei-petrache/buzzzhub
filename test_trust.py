"""Trusting a folder from the phone. Only temporary files: no account's settings are read or written here."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
import trust


class Trust(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        self.home = self.dir / "home"
        self.work = self.home / "work"
        self.work.mkdir(parents=True)
        self.file = self.home / ".claude.json"
        self.write({"projects": {}, "name": "Știri", "n": 1.5})
        p = mock.patch.object(Path, "home", staticmethod(lambda: self.home))
        p.start()
        self.addCleanup(p.stop)

    def write(self, d):
        self.file.write_text(json.dumps(d), encoding="utf-8")

    def read(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def test_only_the_answer_is_added(self):
        self.assertTrue(trust.accept(self.work))
        self.assertEqual(self.read(), {"projects": {self.work.as_posix(): {"hasTrustDialogAccepted": True}}, "name": "Știri", "n": 1.5})
        self.assertTrue(server._trusted(self.work))
        self.assertEqual(sorted(x.name for x in self.home.iterdir()), [".claude.json", "work"])

    def test_what_claude_knows_of_the_folder_stays(self):
        name = self.work.as_posix().upper()
        self.write({"projects": {name: {"hasTrustDialogAccepted": False, "allowedTools": ["x"]}}})
        self.assertTrue(trust.accept(self.work))
        self.assertEqual(self.read()["projects"], {name: {"hasTrustDialogAccepted": True, "allowedTools": ["x"]}})

    def test_never_the_home_folder_or_above(self):
        for d in (self.home, self.dir, Path(self.dir.anchor)):
            self.assertTrue(trust.too_wide(d))
            self.assertFalse(trust.accept(d))
        (self.home / ".git").mkdir()                 # a repository in the home folder would cover all of it
        self.assertFalse(trust.accept(self.work))
        self.assertEqual(self.read()["projects"], {})

    def test_a_repository_and_its_worktree(self):
        repo, tree = self.home / "repo", self.home / "tree"
        (repo / ".git" / "worktrees" / "t").mkdir(parents=True)
        (repo / "sub").mkdir()
        tree.mkdir()
        (tree / ".git").write_text(f"gitdir: {(repo / '.git' / 'worktrees' / 't').as_posix()}\n")
        self.assertEqual((trust.key(repo / "sub"), trust.key(tree), trust.key(self.work)), (repo, repo, self.work))
        self.assertFalse(server._trusted(tree))
        self.assertTrue(trust.accept(tree))
        self.assertTrue(server._trusted(tree))

    def test_a_file_that_cannot_be_used_is_left_alone(self):
        self.file.write_text("{half", encoding="utf-8")
        self.assertFalse(trust.accept(self.work))
        self.assertEqual(self.file.read_text(encoding="utf-8"), "{half")
        self.assertFalse((self.home / ".claude.json.lock").exists())

    def test_waits_for_claude(self):
        (self.home / ".claude.json.lock").mkdir()
        with mock.patch.object(trust, "WAIT", 0.1):
            self.assertFalse(trust.accept(self.work))
            self.assertEqual(self.read()["projects"], {})
            with mock.patch.object(trust, "STALE", -1):
                self.assertTrue(trust.accept(self.work))

    def move(self, folder, accept=""):
        return server._move_untrusted({"name": "B"}, None, str(folder), accept)

    def test_moving_asks_then_goes_on(self):
        asked = self.move(self.work)
        self.assertEqual(asked, (False, "mv_untrusted", {"to": "B", "dir": str(self.work)}))
        self.assertEqual(self.move(self.work, str(self.home / "other"))[1], "mv_trust_failed")      # not the folder shown
        self.assertEqual(self.read()["projects"], {})
        self.assertIsNone(self.move(self.work, asked[2]["dir"]))
        self.assertEqual(self.move(self.home)[1], "mv_home")

    def new(self, accept="", window=False, **d):
        def start(d, lang, home, **k):
            return (True, "agent_bg", {}) if server._trusted(d["folder"], home) else (False, "not_trusted", {})
        with mock.patch.object(server, "new_agent", start), mock.patch.object(server, "load_config", lambda: {}):
            return server.agent_new(dict({"name": "N", "text": "hi", "folder": str(self.work)}, **d), window=window, accept=accept)

    def test_a_new_agent_asks_then_starts(self):
        self.assertEqual(self.new(), (False, "phone_trust", {"dir": str(self.work), "to": "Claude"}))
        self.assertEqual(self.new(str(self.work), window=True)[1], "not_trusted")       # at the computer Claude asks itself
        self.assertEqual(self.new(trust=str(self.work))[1], "phone_trust")              # the request alone says nothing
        self.assertEqual(self.new(str(self.work))[:2], (True, "agent_bg"))
        self.assertEqual(self.new(folder="")[1], "phone_home")

    def test_the_project_folder_is_not_the_home_folder(self):
        rows = {"1": dict(project="Shop", cwd_start=str(self.home), cwd=str(self.home)),
                "2": dict(project="Shop", cwd_start=str(self.home), cwd=str(self.work))}
        with mock.patch.object(server, "_latest", rows):
            self.assertEqual(server.project_folder("Shop", {}), (self.work, False))


class OnlyThePhone(unittest.TestCase):
    """The word "trust" in a request counts only when it comes from a paired phone."""
    def post(self, path, d, remote):
        h = server.H.__new__(server.H)
        raw = json.dumps(d).encode()
        h.path, h.headers, h.rfile, h.remote = path, {"Content-Length": str(len(raw))}, mock.Mock(read=lambda n: raw), remote
        with mock.patch.object(h, "_foreign", return_value=False), mock.patch.object(h, "_phone_post", return_value=False), \
                mock.patch.object(h, "_result"), mock.patch.object(server, "move") as move, mock.patch.object(server, "agent_new") as new:
            h._do_post()
        return (move if path == "/api/move" else new).call_args.kwargs["accept"]

    def test_it(self):
        for path, d in (("/api/move", {"id": "a" * 36, "to": "B"}), ("/api/manage", {"op": "agent_new"})):
            for remote, want in ((True, "X"), (False, "")):
                self.assertEqual(self.post(path, dict(d, trust="X"), remote), want)


if __name__ == "__main__":
    unittest.main()
