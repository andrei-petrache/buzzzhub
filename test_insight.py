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
import review
import server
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


class Chat(Base):
    def test_whole_messages_folded_steps_and_answers(self):
        long, q = "line one\n" + "x" * 3000, "Push to main?"
        queued = {"type": "attachment", "timestamp": iso(650), "attachment": {"type": "queued_command", "prompt": "and the docs"}}
        note = dict(queued, attachment={"type": "queued_command", "prompt": "<task-notification><summary>Tests ended</summary>"})
        sent = ('<cross-session-message from="p" from-name="relay-1">' + server.SIGNATURE["ro"].format(who="Someone")
                + "\nda, continuă</cross-session-message>")
        f = write(self.dir / "c.jsonl", user(900, long),
                  says(890, use("1", "Read", file_path="C:/x/a.py")), result(889, "1"),
                  says(880, use("2", "Bash", command="pytest")), result(870, "2", "boom", True), queued, note,
                  says(640, use("3", "AskUserQuestion", questions=[{"question": q, "options": []}])),
                  result(630, "3", "answered", toolUseResult={"questions": [], "answers": {q: "Yes"}}),
                  {"type": "attachment", "timestamp": iso(620), "attachment": {"type": "queued_command", "prompt": sent}},
                  user(610, '<cross-session-message from="p" from-name="ops">hello</cross-session-message>', isMeta=True),
                  says(600, {"type": "text", "text": "**Done**\n\n- one"}, stop="end_turn"))
        r = timeline.chat(f)
        self.assertEqual([i["k"] for i in r["items"]], ["me", "steps", "me", "steps", "ask", "me", "other", "agent"])
        me, steps, late, _, ask, mine, other, last = r["items"]
        self.assertEqual((me["text"], late["text"], mine["text"], other["who"]), (long, "and the docs", "da, continuă", "ops"))
        self.assertEqual([s["kind"] for s in steps["steps"]], ["read", "test"])
        self.assertEqual(steps["steps"][1]["error"], "boom")
        self.assertEqual((ask["questions"], ask["answers"]), ([q], {q: "Yes"}))
        self.assertEqual(last["text"], "**Done**\n\n- one")
        self.assertFalse(r["cut"])
        self.assertTrue(all("full" not in e for e in timeline.read(f)["events"]))

    def test_files_an_agent_sent(self):
        pic, doc = self.dir / "a room.png", self.dir / "notes.html"
        pic.write_bytes(b"\x89PNG")
        doc.write_text("<b>x</b>")
        (self.dir / "secret.txt").write_text("x")
        no = {"type": "tool_use", "id": "toolu_read1", "name": "Read", "input": {"files": [str(self.dir / "secret.txt")]}}
        f = write(self.dir / "c.jsonl", user(900, "show me"),
                  dict(says(890, use("toolu_sent1", "SendUserFile", files=[str(pic), "notes.html", "gone.png", "//host/share/a.png"],
                                     caption="Two files")), cwd=str(self.dir)), result(889, "toolu_sent1"),
                  says(880, use("toolu_sent2", "SendUserFile", files=[str(pic)])), result(879, "toolu_sent2", "no", True),
                  says(870, no), result(869, "toolu_read1"),
                  says(860, use("toolu_sent3", "SendUserFile", files=[str(pic)])))
        items = timeline.chat(f)["items"]
        self.assertEqual([i["k"] for i in items], ["me", "files", "steps"])
        self.assertEqual((items[1]["id"], items[1]["text"]), ("toolu_sent1", "Two files"))
        self.assertEqual([(x["name"], bool(x.get("gone"))) for x in items[1]["files"]],
                         [("a room.png", False), ("notes.html", False), ("gone.png", True), ("a.png", True)])
        self.assertNotIn(self.dir.name, json.dumps(items))                     # no path reaches the page
        self.assertNotIn("cwd", timeline.read(f)["events"][2])
        self.assertEqual([timeline.sent(f, "toolu_sent1", n) for n in range(5)], [pic, doc, None, None, None])
        for call in ("toolu_sent2", "toolu_sent3", "toolu_read1", "toolu_other", "", "../../x"):
            self.assertIsNone(timeline.sent(f, call, 0), call)
        self.assertIsNone(timeline.sent(f, "toolu_sent1", -1))

    def test_every_signature_is_recognised(self):
        for lang, s in server.SIGNATURE.items():
            self.assertEqual(timeline._SIGNED.sub("", s.format(who="A B") + "\nhi"), "hi", lang)

    def test_only_what_is_new_is_sent(self):
        f = write(self.dir / "c.jsonl", *[user(900 - n, f"m{n}") for n in range(100)])
        agent = {"id": A, "engine": "claude"}
        with patch.object(server, "_latest", {A: agent}), patch.object(server, "_transcript", return_value=f):
            r = server.agent_chat(A)
            self.assertEqual((len(r["items"]), r["cut"], r["items"][-1]["text"]), (timeline.CHAT_SHOWN, True, "m99"))
            again = server.agent_chat(A, r["sig"])
            self.assertTrue(again["same"])
            self.assertNotIn("items", again)
            self.assertEqual(len(server.agent_chat(A, r["sig"], True)["items"]), 100)
            self.assertEqual(server.agent_chat(B), {"ok": False})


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


class Review(Git):
    def setUp(self):
        super().setUp()
        self.repo = self.dir / "shop"
        self.repo.mkdir()
        self.git(self.repo, "init", "-b", "main")
        (self.repo / "a.txt").write_text("one\ntwo\nthree\n")
        (self.repo / "old.txt").write_text("the same text, long enough to be seen as renamed\n" * 5)
        self.git(self.repo, "add", ".")
        self.git(self.repo, "commit", "-m", "start")
        self.wt = self.dir / "wt"
        self.git(self.repo, "worktree", "add", "-b", "feat", str(self.wt))

    test_repo_and_worktree = test_wsl_only_when_it_runs = None

    def look(self, *edited):
        return review.look("s", {"cwd": str(self.repo)}, {str(self.wt / f): n for n, f in enumerate(edited)})

    def test_all_the_work_of_a_branch(self):
        (self.wt / "a.txt").write_text("one\n2\nthree\n")
        self.git(self.wt, "commit", "-am", "a changed")
        self.git(self.wt, "mv", "old.txt", "ă [new].txt")
        (self.wt / "n.txt").write_text("hello\n")
        (self.wt / ".env").write_text("TOKEN=abc\n")
        index = (self.repo / ".git/worktrees/wt/index").read_bytes()
        first, second = self.look("a.txt", "n.txt")
        self.assertEqual((first["branch"], first["base"], first["landed"], [c["text"] for c in first["commits"]]),
                         ("feat", "main", False, ["a changed"]))
        self.assertEqual({f["path"]: (f["s"], f["add"], f["del"], f["mine"], f["hidden"]) for f in first["files"]},
                         {"a.txt": ("M", 1, 1, True, False), "ă [new].txt": ("R", 0, 0, False, False),
                          "n.txt": ("?", None, None, True, False), ".env": ("?", None, None, False, True)})
        self.assertEqual((second["branch"], second["files"], second["landed"]), ("main", [], True))
        top = first["folder"]
        self.assertEqual(review.diff("s", top, "a.txt")["rows"],
                         [["@", 1, 1, ""], [" ", 1, 1, "one"], ["-", 2, None, "two"], ["+", None, 2, "2"], [" ", 3, 3, "three"]])
        self.assertEqual(review.diff("s", top, "n.txt")["rows"][1:], [["+", None, 1, "hello"]])
        self.assertEqual(review.diff("s", top, "ă [new].txt")["rows"], [])
        self.assertEqual(review.diff("s", top, ".env"), {"hidden": True, "rows": [], "cut": False})
        cid = first["commits"][0]["id"]
        self.assertEqual([(f["path"], f["mine"]) for f in review.commit("s", top, cid, {})], [("a.txt", False)])
        self.assertEqual(len(review.diff("s", top, "a.txt", cid)["rows"]), 5)
        self.assertEqual((self.repo / ".git/worktrees/wt/index").read_bytes(), index)

    def test_the_page_gets_it(self):
        import server
        (self.wt / "a.txt").write_text("one\n")
        agent = {"id": "s", "engine": "claude", "cwd": str(self.repo)}
        events = [{"kind": "edit", "t": 9, "text": "a.txt", "ok": True, "detail": str(self.wt / "a.txt")}]
        with patch.object(server, "_latest", {"s": agent}), patch.object(server, "agent_timeline", return_value={"events": events}), \
                patch.object(server.usage.INDEX, "files", {}):
            got = server.agent_review({"sid": ["s"]})
            r = got["repos"][0]
            self.assertEqual((got["ok"], got["tests"], r["files"][0]["mine"]), (True, None, True))
            q = {"sid": ["s"], "folder": [r["folder"]]}
            self.assertEqual(len(server.agent_review(dict(q, file=["a.txt"]))["rows"]), 4)
            self.assertEqual(len(server.agent_review(dict(q, commit=[r["commits"][0]["id"]]))["files"]), 2)
            self.assertFalse(server.agent_review(dict(q, file=["../x"]))["ok"])
            self.assertFalse(server.agent_review({"sid": ["other"]})["ok"])

    def test_only_what_was_listed_opens(self):
        (self.dir / "private.txt").write_text("x")
        top = self.look("a.txt")[0]["folder"]
        self.assertIsNone(review.diff("s", top, "../private.txt"))
        self.assertIsNone(review.diff("s", top, "a.txt"))               # not changed
        self.assertIsNone(review.diff("s", str(self.dir), "a.txt"))
        self.assertIsNone(review.diff("other", top, "a.txt"))
        self.assertIsNone(review.commit("s", top, "--output=x", {}))
        self.assertIsNone(review.diff("s", top, "a.txt", "HEAD~1"))

    def test_first_files_of_a_new_repository(self):
        new = self.dir / "new"
        new.mkdir()
        self.git(new, "init", "-b", "main")
        (new / "a.txt").write_text("x\n")
        self.git(new, "add", ".")
        got = review.look("s", {"cwd": str(new)}, {})[0]
        self.assertEqual([(f["path"], f["s"]) for f in got["files"]], [("a.txt", "A")])
        self.assertEqual(review.diff("s", got["folder"], "a.txt")["rows"][1:], [["+", None, 1, "x"]])

    def test_long_and_binary_files(self):
        got, cut = review.rows("@@ -0,0 +1,9999 @@\n" + "+x\n" * 9999)
        self.assertEqual((len(got), cut), (review.ROWS, True))
        (self.wt / "b.bin").write_bytes(bytes(range(256)) * 9)
        self.assertTrue(review.diff("s", self.look("b.bin")[0]["folder"], "b.bin")["binary"])

    def test_secret_names(self):
        for name in (".env", ".env.local", "a/id_rsa", "server.pem", "credentials.json", "app-secrets.yml", ".npmrc"):
            self.assertTrue(review.secret(name), name)
        for name in (".env.example", "secret_santa.py", "environment.ts", "keys.md", "credentials.py"):
            self.assertFalse(review.secret(name), name)

    def test_tests_before_the_last_change(self):
        test = {"kind": "test", "t": 5, "text": "Run", "ok": True}
        edit = lambda t, ok=True: {"kind": "edit", "t": t, "text": "a", "ok": ok}
        self.assertFalse(review.tests([edit(1), test, edit(9, False)])["changed_after"])
        self.assertTrue(review.tests([test, edit(9)])["changed_after"])
        self.assertIsNone(review.tests([edit(1)]))


if __name__ == "__main__":
    unittest.main()
