"""The timeline, the git summary and the rule about two agents on one file, on made-up data."""
import json
import subprocess
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import gitinfo
import signals
import timeline
import usage

A, B, C = (f"{n}0000000-0000-4000-8000-000000000000" for n in "123")
NOW = time.time()


def iso(ago):
    return datetime.fromtimestamp(NOW - ago, timezone.utc).isoformat().replace("+00:00", "Z")


def write(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n", encoding="utf-8")
    return path


def says(ago, *content, stop="tool_use"):
    return {"type": "assistant", "timestamp": iso(ago), "message": {"stop_reason": stop, "content": list(content)}}


def use(id_, name, **inp):
    return {"type": "tool_use", "id": id_, "name": name, "input": inp}


def result(ago, id_, text="ok", error=False, **extra):
    return {"type": "user", "timestamp": iso(ago), "message": {"content": [
        {"type": "tool_result", "tool_use_id": id_, "content": text, "is_error": error}]}, **extra}


def user(ago, text, **extra):
    return {"type": "user", "timestamp": iso(ago), "message": {"content": text}, **extra}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)


class Timeline(Base):
    def test_what_happened_and_how_it_ended(self):
        f = write(self.dir / "t.jsonl",
                  user(900, "fix the bug"),
                  says(890, use("1", "Read", file_path="C:/x/a.py")), result(889, "1"),
                  says(888, use("2", "Read", file_path="C:/x/b.py")), result(887, "2"),
                  says(880, use("3", "Bash", command="cd x && python -m pytest -q", description="Run the tests")),
                  result(860, "3", "1 failed", True),
                  says(850, use("4", "Edit", file_path="C:/x/a.py")), result(849, "4"),
                  says(840, use("5", "Bash", command="git -C x commit -m done")),
                  result(839, "5", "The user doesn't want to proceed with this tool use.", True),
                  user(700, 'Another session: <cross-session-message from="p" from-name="relay-7">[message from ops, via '
                            'the BuzzzHub bridge. To answer, use the tool]\nhurry up</cross-session-message>', isMeta=True),
                  user(690, "<system-reminder>x</system-reminder>"), user(680, "hidden", isMeta=True),
                  dict(says(670, {"type": "text", "text": "inner"}), isSidechain=True),
                  says(600, {"type": "text", "text": "All done."}, stop="end_turn"))
        with open(f, "ab") as h:
            h.write(b'{"type":"assistant","timestamp":"2026')              # a line still being written
        r = timeline.read(f)
        self.assertFalse(r["cut"])
        self.assertEqual([e["kind"] for e in r["events"]], ["start", "you", "read", "test", "edit", "git", "in", "done"])
        _, _, read, test, edit, git, got, _ = r["events"]
        self.assertEqual(read["n"], 2)
        self.assertEqual((test["ok"], test["ms"], test["error"]), (False, 20000, "1 failed"))
        self.assertTrue(edit["ok"])
        self.assertTrue(git["refused"])
        self.assertEqual(got["text"], "ops: hurry up")

    def test_only_real_tests_and_git_changes_get_the_label(self):
        for cmd, kind in {"npm run test:unit": "test", "python -m unittest test_a": "test", "cargo test": "test",
                          "git push origin main": "git", "git log --oneline": "cmd", "git status": "cmd",
                          "cat latest.txt": "cmd", "echo git; echo commit": "cmd"}.items():
            self.assertEqual(timeline.command_kind(cmd), kind, cmd)

    def test_codex(self):
        item = lambda ago, **it: {"type": "event_msg", "timestamp": iso(ago), "payload": {"type": "item_completed", "item": it}}
        f = write(self.dir / "rollout-x.jsonl", {"type": "session_meta", "timestamp": iso(99), "payload": {}},
                  item(90, type="UserMessage", content=[{"text": "add tests"}]),
                  item(80, type="FileChange", changes={"C:/x/a.py": {}}, status="completed"),
                  item(70, type="CommandExecution", command="pytest", status="failed", aggregated_output="boom"),
                  item(60, type="AgentMessage", content=[{"text": "Finished"}]),
                  {"type": "event_msg", "timestamp": iso(59), "payload": {"type": "task_complete", "last_agent_message": "Finished"}})
        r = timeline.read(f, "codex")["events"]
        self.assertEqual([(e["kind"], e["ok"]) for e in r],
                         [("start", None), ("you", None), ("edit", True), ("test", False), ("done", None)])


class Overlap(Base):
    def states(self, **by):
        out = {}
        for path, rows in by.items():
            f = write(self.dir / path, *rows)
            s = usage._new_state()
            usage._scan(f, f.stat(), s)
            out[str(f)] = s
        return out

    def edit(self, ago, file):
        return result(ago, "1", toolUseResult={"filePath": file, "structuredPatch": []})

    def test_two_agents_on_one_file(self):
        s = self.states(**{f"{A}.jsonl": [self.edit(600, "C:/x/a.py"), self.edit(500, "C:/x/own.py")],
                           f"{B}/subagents/agent-1.jsonl": [self.edit(60, "C:/x/a.py")]})
        got = signals.overlaps(s, {A, B}, NOW)
        self.assertEqual([(x["file"], [a["sid"] for a in x["agents"]]) for x in got], [("C:/x/a.py", [B, A])])
        self.assertEqual(signals.overlaps(s, {A}, NOW), [])

    def test_no_alarm(self):
        s = self.states(**{f"{A}.jsonl": [self.edit(6000, "C:/x/a.py"), self.edit(50, "C:/w1/b.py"), self.edit(9, "C:/u/.claude/m.md")],
                           f"{A}/subagents/agent-1.jsonl": [self.edit(40, "C:/w1/b.py")],            # its own sub-agent
                           f"{B}.jsonl": [self.edit(60, "C:/x/a.py"), self.edit(9, "C:/u/.claude/m.md")],  # long after
                           f"{C}.jsonl": [self.edit(30, "C:/w2/b.py")]})                              # another worktree
        self.assertEqual(signals.overlaps(s, {A, B, C}, NOW), [])


class Git(Base):
    def git(self, folder, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-C", str(folder), *args],
                       check=True, capture_output=True)

    def test_repo_and_worktree(self):
        repo = self.dir / "shop"
        repo.mkdir()
        self.git(repo, "init", "-b", "main")
        (repo / "a.txt").write_text("1")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-m", "First | commit")
        self.git(repo, "worktree", "add", "-b", "feat", str(self.dir / "wt"))
        (repo / "ă nou.txt").write_text("2")
        self.git(repo, "mv", "a.txt", "b.txt")
        agent = lambda title, cwd, age: {"title": title, "cwd": str(cwd), "age": age}
        before = (repo / ".git/index").read_bytes()
        got = gitinfo.project([agent("one", repo, 5), agent("two", self.dir / "wt", 1), agent("none", self.dir, 2),
                               agent("gone", self.dir / "missing", 3)])
        self.assertEqual([(r["name"], r["main"], r["branch"], r["changed"], r["agents"]) for r in got],
                         [("shop", False, "feat", 0, ["two"]), ("shop", True, "main", 2, ["one"])])
        self.assertEqual(sorted(got[1]["files"]), [["??", "ă nou.txt"], ["R", "b.txt"]])
        self.assertEqual(got[1]["commits"][0]["text"], "First | commit")
        self.assertEqual((repo / ".git/index").read_bytes(), before)

    def test_wsl_only_when_it_runs(self):
        shop = r"\\wsl.localhost\Ubuntu\home\me\shop"
        self.assertEqual(gitinfo.in_wsl(shop), ("Ubuntu", "/home/me/shop"))
        self.assertIsNone(gitinfo.in_wsl(r"C:\work"))
        self.assertIsNone(gitinfo.in_wsl(r"\\server\share"))
        agents = [{"title": "one", "cwd": shop, "age": 1}, {"title": "in", "wsl": True, "distro": "Ubuntu", "cwd": "/home/me/shop", "age": 2}]
        asked = []

        def run(cmd, **_):
            asked.append(cmd)
            out = ("/home/me/shop\n.git\n" if "rev-parse" in cmd else "## main...origin/main [behind 3]\0" if "status" in cmd else "")
            return subprocess.CompletedProcess(cmd, 0, out.encode(), b"")
        with patch.object(gitinfo.subprocess, "run", run), patch.object(gitinfo, "_cache", {}):
            with patch.object(gitinfo, "_running", return_value=set()):
                self.assertEqual(gitinfo.project(agents), [])
                self.assertEqual(asked, [])                     # a stopped one is not started
            gitinfo._cache.clear()
            with patch.object(gitinfo, "_running", return_value={"ubuntu"}):
                got = gitinfo.project(agents)
        self.assertEqual([(r["name"], r["main"], r["behind"], r["agents"]) for r in got], [("shop", True, 3, ["one", "in"])])
        self.assertTrue(all(c[:4] == ["wsl.exe", "-d", "Ubuntu", "--exec"] for c in asked))


if __name__ == "__main__":
    unittest.main()
