"""Git from Studio: only what the page showed is committed or sent, and nothing is forced."""
import os
import unittest
from pathlib import Path
from unittest import mock

import gitinfo
import gitwork
import server
from test_tasks import Base, git


class Git(Base):
    def setUp(self):
        super().setUp()
        self.patch(gitinfo, "seen", {})
        self.shop = self.repo()
        for k, v in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
            git(self.shop, "config", k, v)
        self.server = self.dir / "server.git"
        git(self.dir, "init", "-q", "--bare", "-b", "main", str(self.server))
        git(self.shop, "remote", "add", "origin", str(self.server))
        git(self.shop, "push", "-q", "-u", "origin", "main")
        self.folder = self.open(self.shop)

    def open(self, folder):
        top = gitinfo._top(str(folder))
        gitinfo._repo(*top)
        return top[0]

    def do(self, op, folder=None, **d):
        s = gitwork.state(folder or self.folder)
        r = s.get("remote") or {}
        return gitwork.act(dict({"op": op, "folder": s["folder"], "head": s["head"], "branch": s["branch"], "url": r.get("url"), "there": r.get("there")}, **d))

    def files(self, *names):
        return {f["path"]: f["stamp"] for f in gitwork.state(self.folder)["files"] if f["path"] in names}


class Commit(Git):
    def test_only_the_chosen_files(self):
        (self.shop / "web" / "a.txt").write_text("b")
        (self.shop / "new [1].txt").write_text("n")
        (self.shop / "other.txt").write_text("o")
        (self.shop / "staged.txt").write_text("s")
        git(self.shop, "add", "staged.txt")
        r = self.do("git_commit", text="# 1\n\nwhy", files=self.files("web/a.txt", "new [1].txt"))
        self.assertEqual((r[0], r[1], r[2]["n"]), (True, "git_committed", 2), r)
        self.assertEqual(set(git(self.shop, "show", "--name-only", "--format=").splitlines()), {"web/a.txt", "new [1].txt"})
        self.assertEqual(git(self.shop, "log", "-1", "--format=%s"), "# 1")
        self.assertEqual(git(self.shop, "status", "--porcelain").splitlines(), ["A  staged.txt", "?? other.txt"])

    def test_removed_and_renamed(self):
        git(self.shop, "mv", "web/a.txt", "b.txt")
        f = gitwork.state(self.folder)["files"]
        self.assertEqual([(x["path"], x["old"]) for x in f], [("b.txt", "web/a.txt")])
        self.assertTrue(self.do("git_commit", text="move", files=self.files("b.txt"))[0])
        (self.shop / "b.txt").unlink()
        self.assertTrue(self.do("git_commit", text="gone", files=self.files("b.txt"))[0])
        self.assertEqual(git(self.shop, "status", "--porcelain") + git(self.shop, "ls-files"), "")

    def test_changed_after_it_was_shown(self):
        (self.shop / "new.txt").write_text("n")
        seen = self.files("new.txt")
        (self.shop / "new.txt").write_text("password")
        self.assertEqual(self.do("git_commit", text="x", files=seen)[1], "git_changed")
        self.assertEqual(self.do("git_commit", text="x", files={"nope": ""})[1], "git_changed")
        self.assertEqual(self.do("git_commit", text="x", files=self.files("new.txt"), head="0" * 40)[1], "git_changed")
        self.assertEqual(self.do("git_commit", text=" ", files=self.files("new.txt"))[1], "git_no_text")
        self.assertEqual(self.do("git_commit", text="x", files={})[1], "git_no_files")
        self.assertEqual(self.do("git_commit", folder=self.folder, text="x", files=self.files("new.txt"), branch="other")[1], "git_changed")
        self.assertEqual(gitwork.act({"op": "git_commit", "folder": str(self.dir)})[1], "git_changed")     # never listed

    def test_a_hook_says_no(self):
        hook = self.shop / ".git" / "hooks" / "pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho 'tests failed'\nexit 1\n", newline="\n")
        hook.chmod(0o755)
        (self.shop / "new.txt").write_text("n")
        ok, code, p = self.do("git_commit", text="x", files=self.files("new.txt"))
        self.assertEqual((ok, code), (False, "git_failed"))
        self.assertIn("tests failed", p["err"])
        self.assertEqual(git(self.shop, "status", "--porcelain"), "?? new.txt")         # as it was

    def test_first_commit_and_secrets(self):
        r = self.dir / "fresh"
        r.mkdir()
        git(r, "init", "-q", "-b", "main")
        git(r, "config", "user.name", "t"), git(r, "config", "user.email", "t@example.com")
        (r / ".env").write_text("KEY=1")
        (r / "a.txt").write_text("a")
        s = gitwork.state(self.open(r))
        self.assertEqual([(f["path"], f["hidden"]) for f in s["files"]], [(".env", True), ("a.txt", False)])
        self.assertEqual((s["who"], s["head"], s["remote"]), ("t <t@example.com>", "", None))
        self.assertTrue(self.do("git_commit", folder=s["folder"], text="first", files={"a.txt": s["files"][1]["stamp"]})[0])
        self.assertEqual(git(r, "ls-files"), "a.txt")


class Send(Git):
    def commit(self, name="n.txt"):
        (self.shop / name).write_text(name)
        git(self.shop, "add", name)
        git(self.shop, "commit", "-qm", "add " + name)

    def test_what_was_shown_goes(self):
        self.commit(), self.commit(".env")
        r = gitwork.state(self.folder)["remote"]
        self.assertEqual((r["ahead"], r["files"], r["secret"], [c["text"] for c in r["commits"]]), (2, 2, [".env"], ["add .env", "add n.txt"]))
        self.assertEqual(self.do("git_push", url="https://elsewhere")[1], "git_changed")
        seen = gitwork.state(self.folder)["head"]
        self.commit("later.txt")
        self.assertEqual(self.do("git_push", head=seen)[1], "git_changed")
        self.assertEqual(self.do("git_push")[:2], (True, "git_pushed"))
        self.assertEqual(git(self.server, "log", "-1", "--format=%s", "main"), "add later.txt")
        self.assertEqual(gitwork.state(self.folder)["remote"]["ahead"], 0)

    def test_a_branch_goes_to_its_own_name(self):
        git(self.shop, "tag", "-a", "v1", "-m", "v1")
        git(self.shop, "config", "push.followTags", "true")
        git(self.shop, "switch", "-qc", "work", "--track", "origin/main")             # git itself could send this one to main
        self.commit()
        self.assertEqual(gitwork.state(self.folder)["base"], "main")
        self.assertTrue(self.do("git_push")[0])
        self.assertEqual(git(self.server, "branch", "--format=%(refname:short)").split(), ["main", "work"])
        self.assertEqual((git(self.server, "log", "--format=%s", "main"), git(self.server, "tag")), ("first", ""))

    def test_the_server_has_more(self):
        git(self.dir, "clone", "-q", str(self.server), "other")
        (self.dir / "other" / "x.txt").write_text("x")
        git(self.dir / "other", "add", "."), git(self.dir / "other", "commit", "-qm", "theirs"), git(self.dir / "other", "push", "-q")
        self.assertEqual(self.do("git_pull")[1:], ("git_pulled", {"n": 1}))
        self.assertEqual(self.do("git_pull")[1], "git_no_news")
        (self.dir / "other" / "y.txt").write_text("y")
        git(self.dir / "other", "add", "."), git(self.dir / "other", "commit", "-qm", "theirs 2"), git(self.dir / "other", "push", "-q")
        self.commit()
        self.assertEqual(self.do("git_push")[1], "git_behind")
        self.assertEqual(self.do("git_pull")[1], "git_diverged")
        self.assertEqual(git(self.server, "log", "-1", "--format=%s", "main"), "theirs 2")      # nothing was forced

    def test_pull_request(self):
        self.assertEqual(self.do("git_pr", title="t", base="main")[1], "git_no_github")
        git(self.shop, "switch", "-qc", "work")
        self.commit()
        with mock.patch.object(gitwork, "_slug", lambda url: "me/shop"), mock.patch.object(gitwork, "_call", side_effect=gitwork._call) as call:
            self.assertEqual(self.do("git_pr", title="t", base="main")[1], "git_push_first")
            self.assertTrue(self.do("git_push")[0])
            self.assertEqual(self.do("git_pr", title="t", base="nope")[1], "git_no_base")
            self.assertEqual(self.do("git_pr", title="t", base="work")[1], "git_no_base")
            call.side_effect = lambda program, *a, **k: (0, "https://github.com/me/shop/pull/7") if program == "gh" else (1, "")
            r = self.do("git_pr", title="--web", text="why", base="main", draft=True)
        self.assertEqual(r, (True, "git_pr", {"url": "https://github.com/me/shop/pull/7"}))
        args = call.call_args[0]
        self.assertEqual(args[:4] + args[-1:], ("gh", "pr", "create", "--repo", "--draft"))
        self.assertIn("--title=--web", args)

    def test_addresses(self):
        for url in ("https://github.com/me/shop.git", "git@github.com:me/shop.git", "ssh://git@github.com/me/shop", "https://github.com/me/shop/"):
            self.assertEqual(gitwork._slug(url), "me/shop", url)
        self.assertEqual([gitwork._slug(u) for u in ("https://notgithub.com/me/shop", "https://example.com/me/shop")], ["", ""])
        self.assertEqual(gitwork._plain("to https://me:key@example.com/x"), "to https://example.com/x")
        git(self.shop, "remote", "set-url", "origin", "https://me:key@example.com/x.git")
        self.assertNotIn("key", str(gitwork.state(self.folder)))


class Copy(Git):
    def setUp(self):
        super().setUp()
        self.path = Path(gitwork.make(str(self.shop), "Cart")[1])
        self.copy = self.open(self.path)

    def commit(self, folder, name, text):
        (Path(folder) / name).write_text(text)
        git(folder, "add", "."), git(folder, "commit", "-qm", name)

    def test_back_and_removed(self):
        self.commit(self.path, "cart.txt", "c")
        (self.shop / "mine.txt").write_text("not saved")
        b = gitwork.state(self.copy)["back"]
        self.assertEqual((b["into"], b["n"], b["copy"]), ("main", 1, True))
        self.assertEqual(self.do("git_merge", self.copy, into="other")[1], "git_changed")
        self.assertEqual(self.do("git_merge", self.copy, into="main")[1:], ("git_merged", {"n": 1, "into": "main"}))
        self.assertTrue((self.shop / "cart.txt").exists() and (self.shop / "mine.txt").exists())
        (self.path / "x").write_text("x")
        self.assertEqual(self.do("git_remove", self.copy)[1], "git_unsaved")
        (self.path / "x").unlink()
        self.assertEqual(self.do("git_remove", self.copy)[1], "git_removed")
        self.assertFalse(self.path.exists())
        self.assertEqual(git(self.shop, "branch", "--format=%(refname:short)"), "main")

    def test_a_conflict_touches_nothing(self):
        self.commit(self.path, "same.txt", "one"), self.commit(self.shop, "same.txt", "two")
        r = self.do("git_merge", self.copy, into="main")
        self.assertEqual(r[1:], ("git_conflict", {"files": "same.txt"}))
        self.assertEqual((git(self.shop, "status", "--porcelain"), (self.shop / "same.txt").read_text()), ("", "two"))

    def test_commits_that_are_nowhere_else_stay(self):
        self.commit(self.path, "cart.txt", "c")
        self.assertEqual(self.do("git_remove", self.copy)[1], "git_removed_kept")
        self.assertIn("task-cart", git(self.shop, "branch"))
        self.assertEqual(self.do("git_remove")[1], "git_changed")                      # the project itself is not a copy

    @unittest.skipUnless(os.name == "nt", "junctions")
    def test_a_link_out_of_the_copy(self):
        import _winapi
        self.commit(self.path, ".gitignore", "node_modules\n")
        keep = self.dir / "modules"
        keep.mkdir()
        (keep / "a.js").write_text("a")
        _winapi.CreateJunction(str(keep), str(self.path / "node_modules"))
        self.assertEqual(self.do("git_remove", self.copy)[1], "git_link")
        self.assertTrue((keep / "a.js").exists())

    def test_an_agent_runs_there(self):
        with mock.patch.object(server, "_latest", {"A": {"title": "cart", "running": True, "cwd": str(self.path)}}):
            self.assertEqual(server.repo_act({"op": "git_remove", "folder": self.copy})[1:], ("git_inuse", {"who": "cart"}))
            look = server.repo_look({"folder": [self.copy]})
            self.assertEqual((look["agents"], look["back"]["busy"]), (["cart"], []))      # in the copy, not in the project itself
        self.assertFalse(server.repo_look({"folder": ["C:/"]})["ok"])


if __name__ == "__main__":
    unittest.main()
