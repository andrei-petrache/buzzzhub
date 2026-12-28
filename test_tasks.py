"""Tasks given to agents: they move by themselves, and an agent can have its own copy of the repository."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import board
import gitwork
import server


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        self.patch(board, "FILE", self.dir / "tasks.json")

    def patch(self, where, name, value):
        p = mock.patch.object(where, name, value)
        p.start()
        self.addCleanup(p.stop)

    def repo(self):
        r = self.dir / "shop"
        (r / "web").mkdir(parents=True)
        (r / "web" / "a.txt").write_text("a")
        git(r, "init", "-q", "-b", "main")
        git(r, "add", ".")
        git(r, "commit", "-qm", "first")
        return r


class Follow(Base):
    def task(self, sent=1000):
        t = board.update({"title": "t"})["task"]
        board.given(t["id"], "A", sent)
        return t["id"]

    def agent(self, status, mtime, **more):
        return [dict({"id": "A", "status": status, "mtime": mtime, "subagents": []}, **more)]

    def state(self, *a, **k):
        return board.follow(*a, **k)[0]["state"]

    def test_moves_with_its_agent(self):
        self.task()
        self.assertEqual(self.state(self.agent("waiting", 900), now=2000), "doing")         # an answer from before
        self.assertEqual(self.state(self.agent("waiting", 1995), now=2000), "doing")        # too soon to say
        self.assertEqual(self.state(self.agent("stuck", 1500), now=2000), "doing")          # it waits for the user
        self.assertEqual(self.state(self.agent("waiting", 1500, ask="x"), now=2000), "doing")
        self.assertEqual(self.state(self.agent("waiting", 1500, subagents=[{"done": False}]), now=2000), "doing")
        self.assertEqual(self.state(self.agent("waiting", 1500), now=2000), "review")
        self.assertEqual(self.state(self.agent("working", 2100), now=2101), "doing")        # asked for more
        self.assertEqual(self.state(self.agent("sleeping", 2200), now=2300), "review")

    def test_the_user_decides(self):
        tid = self.task()
        rev = board.get(tid)["revision"]
        board.follow(self.agent("waiting", 1500), now=2000)
        self.assertEqual(board.get(tid)["revision"], rev)                                    # no conflict for an open editor
        self.assertTrue(board.update({"id": tid, "revision": rev, "state": "done"})["ok"])
        self.assertEqual(self.state(self.agent("working", 9e9), now=9e9), "done")
        board.update({"id": tid, "revision": rev + 1, "state": "doing"})                      # back by hand: not at once to review
        self.assertEqual(self.state(self.agent("waiting", 1500), now=9e9), "doing")

    def test_goes_on_under_another_id(self):
        self.task()
        self.assertEqual(board.follow([dict(self.agent("working", 1)[0], id="B")], {"A": "B"})[0]["agent"], "B")
        board.follow([], {"B": "B"})                                                          # never an endless loop

    def test_delete_and_rename(self):
        t = board.update({"title": "t", "project": "Old"})["task"]
        board.renamed("Old", "New")
        self.assertEqual(board.get(t["id"])["project"], "New")
        self.assertEqual(board.update({"id": t["id"], "revision": 9, "delete": True})["error"], "conflict")
        self.assertTrue(board.update({"id": t["id"], "revision": 1, "delete": True})["ok"])
        self.assertEqual(board.read(), [])
        self.assertFalse(board.update({"delete": True})["ok"])


class Copy(Base):
    def test_make_and_undo(self):
        r = self.repo()
        (r / "web" / "a.txt").write_text("not saved")
        self.assertEqual({k: gitwork.place(r)[k] for k in ("branch", "changed")}, {"branch": "main", "changed": 1})
        work, path, branch = gitwork.make(r / "web", "Plăți: ramburs  parțial!")
        self.assertEqual((Path(path).name, branch), ("plati-ramburs-partial", "task-plati-ramburs-partial"))
        self.assertEqual(Path(work), Path(path) / "web")
        self.assertEqual((Path(work) / "a.txt").read_text(), "a")                             # from the last commit
        self.assertEqual(git(r, "status", "--porcelain"), "M web/a.txt")                      # the copy is not a new file
        two = gitwork.make(r, "Plăți: ramburs parțial")
        self.assertEqual(two[2], branch + "-2")
        self.assertEqual((r / ".git/info/exclude").read_text().count("/.claude/worktrees/"), 1)
        (Path(two[1]) / "new.txt").write_text("work")
        self.assertFalse(gitwork.undo(r, two[1], two[2]))                                     # something in it: it stays
        self.assertTrue((Path(two[1]) / "new.txt").exists())
        self.assertTrue(gitwork.undo(r, path, branch))
        self.assertFalse(Path(path).exists())

    def test_where_it_cannot(self):
        self.assertIsNone(gitwork.place(self.dir))
        self.assertEqual(gitwork.make(self.dir, "x")[:2], (None, "no_repo"))
        git(self.dir, "init", "-q")
        self.assertIsNone(gitwork.place(self.dir))                                            # no commit yet
        self.assertIsNone(gitwork.make(self.dir, "x")[0])
        self.assertEqual([gitwork.slug(x) for x in ("支付", "CON", "a/../b")], ["task", "task-con", "a-b"])


class Give(Base):
    def setUp(self):
        super().setUp()
        self.shop = self.repo()
        self.patch(server, "load_config", lambda: {"projects": [{"name": "Shop"}]})
        self.patch(server, "project_folder", lambda name, cfg: (self.shop, False))
        self.patch(server, "_latest", {"A": {"id": "A", "title": "Refunds", "project": "Shop"}})
        self.task = board.update({"title": "Refunds", "body": "partial", "project": "Shop"})["task"]

    def give(self, result, **d):
        with mock.patch.object(server, "agent_new", return_value=result) as new:
            return server.give_task(dict({"id": self.task["id"], "revision": 1}, **d)), new

    def test_new_agent(self):
        (ok, code, _), new = self.give((True, "agent_bg", {"id": "N"}), where="new")
        d = new.call_args[0][0]
        self.assertEqual((ok, code, d["name"], d["text"], d["background"]), (True, "agent_bg", "Refunds 2", "Refunds\n\npartial", True))
        self.assertEqual([board.get(self.task["id"])[k] for k in ("agent", "state")], ["N", "doing"])
        self.assertEqual(self.give((True, "", {}), where="new")[0][1], "task_changed")          # the old page, pressed again

    def test_copy_and_a_failed_start(self):
        r, new = self.give((False, "phone_trust", {"dir": "x"}), where="copy")
        self.assertEqual(r[1], "phone_trust")
        self.assertFalse(Path(new.call_args[0][0]["folder"]).exists())
        self.assertEqual((git(self.shop, "branch"), board.get(self.task["id"])["state"]), ("* main", "todo"))
        r, new = self.give((True, "agent_bg", {"id": "N"}), where="copy")
        self.assertEqual((r[1], board.get(self.task["id"])["branch"]), ("task_copy_ok", "task-refunds"))
        self.assertTrue(Path(new.call_args[0][0]["folder"]).is_dir())

    def test_existing_agent(self):
        with mock.patch.object(server, "send", return_value=(False, "relay_failed", {})):
            self.assertFalse(self.give(None, where="agent", agent="A")[0][0])
        self.assertEqual(board.get(self.task["id"])["state"], "todo")
        with mock.patch.object(server, "send", return_value=(True, "relayed", {})) as send:
            self.assertTrue(self.give(None, where="agent", agent="A", text="do it")[0][0])
        self.assertEqual(send.call_args[0][:2], ("A", "do it"))
        self.assertEqual(board.get(self.task["id"])["agent"], "A")

    def test_refused(self):
        self.assertEqual(self.give(None, where="else")[0][1], "not_found")
        self.assertEqual(self.give(None, where="new", project="Nope")[0][1], "task_project")
        with mock.patch.object(server, "_giving", {self.task["id"]}):
            self.assertEqual(self.give(None, where="new")[0][1], "task_twice")


if __name__ == "__main__":
    unittest.main()
